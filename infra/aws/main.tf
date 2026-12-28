terraform {
  required_version = ">= 1.6"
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
  callback_urls                        = ["${var.app_origin}/api/session/callback"]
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
  count      = var.database_network == null ? 0 : 1
  name       = "kiranapulse-private"
  subnet_ids = var.database_network.private_subnet_ids
}

resource "aws_security_group" "database" {
  count  = var.database_network == null ? 0 : 1
  name   = "kiranapulse-postgresql"
  vpc_id = var.database_network.vpc_id
}

resource "aws_vpc_security_group_ingress_rule" "api_to_database" {
  count                        = var.database_network == null ? 0 : 1
  security_group_id            = aws_security_group.database[0].id
  referenced_security_group_id = var.database_network.api_security_group_id
  ip_protocol                  = "tcp"
  from_port                    = 5432
  to_port                      = 5432
}

resource "aws_db_instance" "app" {
  count                       = var.database_network == null ? 0 : 1
  identifier                  = "kiranapulse-postgresql"
  engine                      = "postgres"
  engine_version              = "17"
  instance_class              = var.database_network.instance_class
  allocated_storage           = 20
  storage_encrypted           = true
  storage_type                = "gp3"
  db_name                     = "kiranapulse"
  username                    = "kp_owner"
  manage_master_user_password = true
  publicly_accessible         = false
  db_subnet_group_name        = aws_db_subnet_group.app[0].name
  vpc_security_group_ids      = [aws_security_group.database[0].id]
  backup_retention_period     = 7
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
