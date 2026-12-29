terraform {
  required_version = ">= 1.11"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
}

provider "aws" {
  region = "ap-south-1"
}

variable "cognito_domain_prefix" {
  type = string
}

variable "app_origin" {
  type    = string
  default = "http://localhost:3000"
}

variable "google_sign_in_enabled" {
  type    = bool
  default = false
}

variable "database_network" {
  type = object({
    vpc_id                = string
    private_subnet_ids    = set(string)
    api_security_group_id = string
    instance_class        = string
  })
  default = null
}

variable "enable_demo_database" {
  type    = bool
  default = false
}

locals {
  database_enabled = var.enable_demo_database || var.database_network != null
  database_vpc     = var.enable_demo_database ? one(aws_vpc.demo[*].id) : try(var.database_network.vpc_id, null)
  database_subnets = var.enable_demo_database ? toset([
    for subnet in aws_subnet.private : subnet.id
  ]) : try(var.database_network.private_subnet_ids, null)
  database_api_sg = var.enable_demo_database ? one(aws_security_group.task[*].id) : try(var.database_network.api_security_group_id, null)
  database_class  = var.enable_demo_database ? "db.t4g.micro" : try(var.database_network.instance_class, null)
}

resource "aws_cognito_user_pool" "app" {
  name                     = "kiranapulse"
  username_attributes      = ["email"]
  auto_verified_attributes = ["email"]
  admin_create_user_config {
    allow_admin_create_user_only = true
  }
}

resource "aws_cognito_user_pool_client" "web" {
  name                                 = "kiranapulse-web"
  user_pool_id                         = aws_cognito_user_pool.app.id
  generate_secret                      = false
  supported_identity_providers         = var.google_sign_in_enabled ? ["COGNITO", "Google"] : ["COGNITO"]
  allowed_oauth_flows_user_pool_client = true
  allowed_oauth_flows                  = ["code"]
  allowed_oauth_scopes                 = ["openid"]
  callback_urls                        = concat(["${var.app_origin}/api/session/callback"], var.enable_demo_edge ? ["https://${aws_cloudfront_distribution.demo[0].domain_name}/api/session/callback"] : [])
  logout_urls                          = ["${var.app_origin}/workspace"]
  prevent_user_existence_errors        = "ENABLED"
}

resource "aws_cognito_user_pool_domain" "app" {
  domain       = var.cognito_domain_prefix
  user_pool_id = aws_cognito_user_pool.app.id
}

resource "aws_cognito_user_pool_ui_customization" "web" {
  user_pool_id = aws_cognito_user_pool.app.id
  client_id    = aws_cognito_user_pool_client.web.id
  css          = file("${path.module}/cognito.css")
  image_file   = filebase64("${path.module}/cognito-wordmark.png")
  depends_on   = [aws_cognito_user_pool_domain.app]
}

resource "aws_db_subnet_group" "app" {
  count      = local.database_enabled ? 1 : 0
  name       = "kiranapulse-private"
  subnet_ids = local.database_subnets

  lifecycle {
    precondition {
      condition     = !var.enable_demo_database || var.enable_demo_network
      error_message = "Enable the demo network before enabling the demo database."
    }
  }
}

resource "aws_security_group" "database" {
  count  = local.database_enabled ? 1 : 0
  name   = "kiranapulse-postgresql"
  vpc_id = local.database_vpc
}

resource "aws_vpc_security_group_ingress_rule" "api_to_database" {
  count                        = local.database_enabled ? 1 : 0
  security_group_id            = aws_security_group.database[0].id
  referenced_security_group_id = local.database_api_sg
  ip_protocol                  = "tcp"
  from_port                    = 5432
  to_port                      = 5432
}

resource "aws_vpc_security_group_egress_rule" "task_to_database" {
  count                        = var.enable_demo_database ? 1 : 0
  security_group_id            = local.database_api_sg
  referenced_security_group_id = aws_security_group.database[0].id
  ip_protocol                  = "tcp"
  from_port                    = 5432
  to_port                      = 5432
}

resource "aws_db_instance" "app" {
  count                       = local.database_enabled ? 1 : 0
  identifier                  = "kiranapulse-postgresql"
  engine                      = "postgres"
  engine_version              = "17"
  instance_class              = local.database_class
  multi_az                    = false
  allocated_storage           = 20
  storage_encrypted           = true
  storage_type                = "gp3"
  db_name                     = "kiranapulse"
  username                    = "kp_owner"
  manage_master_user_password = true
  publicly_accessible         = false
  db_subnet_group_name        = aws_db_subnet_group.app[0].name
  vpc_security_group_ids      = [aws_security_group.database[0].id]
  backup_retention_period     = var.enable_demo_database ? 1 : 7
  deletion_protection         = true
  final_snapshot_identifier   = "kiranapulse-postgresql-final"
}

output "cognito_issuer" {
  value = "https://cognito-idp.ap-south-1.amazonaws.com/${aws_cognito_user_pool.app.id}"
}

output "cognito_domain" {
  value = "https://${aws_cognito_user_pool_domain.app.domain}.auth.ap-south-1.amazoncognito.com"
}

output "cognito_client_id" {
  value = aws_cognito_user_pool_client.web.id
}

output "database_address" {
  value = one(aws_db_instance.app[*].address)
}
