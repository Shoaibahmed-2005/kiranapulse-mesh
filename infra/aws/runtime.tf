variable "demo_image_tag" {
  type    = string
  default = null
}

variable "demo_task_count" {
  type    = number
  default = 0
}

variable "demo_secret" {
  type      = string
  default   = null
  sensitive = true
  ephemeral = true
}

variable "demo_secret_version" {
  type    = number
  default = 1
}

locals {
  runtime_enabled = var.demo_image_tag != null
  runtime_count   = local.runtime_enabled ? 1 : 0
  db_tls          = "?sslmode=verify-full&sslrootcert=/app/rds-ca.pem"
  api_image       = local.runtime_enabled ? "${aws_ecr_repository.app["api"].repository_url}:${var.demo_image_tag}" : null
  web_image       = local.runtime_enabled ? "${aws_ecr_repository.app["web"].repository_url}:${var.demo_image_tag}" : null

  db_environment = local.runtime_enabled ? [{
    name  = "DATABASE_URL"
    value = "postgresql://kp_app@${aws_db_instance.app[0].address}:5432/kiranapulse${local.db_tls}"
  }] : []
  api_environment = concat(local.db_environment, [
    { name = "COGNITO_CLIENT_ID", value = aws_cognito_user_pool_client.web.id },
    { name = "COGNITO_ISSUER", value = "https://cognito-idp.ap-south-1.amazonaws.com/${aws_cognito_user_pool.app.id}" },
  ])
  web_environment = local.runtime_enabled ? [
    { name = "APP_ORIGIN", value = "https://${aws_cloudfront_distribution.demo[0].domain_name}" },
    { name = "API_URL", value = "http://127.0.0.1:8000" },
    { name = "COGNITO_DOMAIN", value = "https://${aws_cognito_user_pool_domain.app.domain}.auth.ap-south-1.amazoncognito.com" },
    { name = "COGNITO_CLIENT_ID", value = aws_cognito_user_pool_client.web.id },
    { name = "SECURE_COOKIES", value = "true" },
  ] : []
  secret_arn = local.runtime_enabled ? aws_secretsmanager_secret.demo[0].arn : null
  db_secret = local.runtime_enabled ? [{
    name = "DATABASE_PASSWORD", valueFrom = "${local.secret_arn}:APP_DATABASE_PASSWORD::"
  }] : []
  razorpay_secrets = local.runtime_enabled ? [
    for key in ["RAZORPAY_KEY_ID", "RAZORPAY_KEY_SECRET"] : { name = key, valueFrom = "${local.secret_arn}:${key}::" }
  ] : []
  logs = local.runtime_enabled ? {
    logDriver = "awslogs"
    options = {
      awslogs-group         = aws_cloudwatch_log_group.app[0].name
      awslogs-region        = "ap-south-1"
      awslogs-stream-prefix = "demo"
    }
  } : null
}

resource "aws_secretsmanager_secret" "demo" {
  count = local.runtime_count
  name  = "kiranapulse/demo/runtime"
}

resource "aws_secretsmanager_secret_version" "demo" {
  count                    = local.runtime_count
  secret_id                = aws_secretsmanager_secret.demo[0].id
  secret_string_wo         = var.demo_secret
  secret_string_wo_version = var.demo_secret_version
}

resource "aws_cloudwatch_log_group" "app" {
  count             = local.runtime_count
  name              = "/ecs/kiranapulse-demo"
  retention_in_days = 7
}

resource "aws_iam_role" "execution" {
  for_each = local.runtime_enabled ? toset(["runtime", "bootstrap"]) : toset([])
  name     = "kiranapulse-${each.key}-execution"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow", Action = "sts:AssumeRole", Principal = { Service = "ecs-tasks.amazonaws.com" }
    }]
  })
}

resource "aws_iam_role_policy_attachment" "execution" {
  for_each   = aws_iam_role.execution
  role       = each.value.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy"
}

resource "aws_iam_role_policy" "execution_secrets" {
  for_each = aws_iam_role.execution
  role     = each.value.name
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow", Action = ["secretsmanager:GetSecretValue"]
      Resource = each.key == "bootstrap" ? [local.secret_arn, aws_db_instance.app[0].master_user_secret[0].secret_arn] : [local.secret_arn]
    }]
  })
}

resource "aws_ecs_cluster" "demo" {
  count = local.runtime_count
  name  = "kiranapulse-demo"
}

resource "aws_ecs_task_definition" "demo" {
  count                    = local.runtime_count
  family                   = "kiranapulse-demo"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = 512
  memory                   = 1024
  execution_role_arn       = aws_iam_role.execution["runtime"].arn
  container_definitions = jsonencode([
    {
      name         = "web", image = local.web_image, essential = true, logConfiguration = local.logs
      portMappings = [{ containerPort = 3000, protocol = "tcp" }]
      environment  = local.web_environment
    },
    {
      name        = "api", image = local.api_image, essential = true, logConfiguration = local.logs
      environment = local.api_environment
      secrets     = concat(local.db_secret, local.razorpay_secrets)
    },
    {
      name        = "relay", image = local.api_image, essential = true, logConfiguration = local.logs
      command     = ["python", "relay_worker.py"]
      environment = local.db_environment
      secrets     = local.db_secret
    },
  ])
}

resource "aws_ecs_task_definition" "bootstrap" {
  count                    = local.runtime_count
  family                   = "kiranapulse-bootstrap"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = 256
  memory                   = 512
  execution_role_arn       = aws_iam_role.execution["bootstrap"].arn
  container_definitions = jsonencode([{
    name    = "bootstrap", image = local.api_image, essential = true, logConfiguration = local.logs
    command = ["python", "scripts/initialize-demo.py"]
    environment = [{
      name  = "DATABASE_URL"
      value = "postgresql://kp_owner@${aws_db_instance.app[0].address}:5432/kiranapulse${local.db_tls}"
    }]
    secrets = concat([{
      name = "DATABASE_PASSWORD", valueFrom = "${aws_db_instance.app[0].master_user_secret[0].secret_arn}:password::"
      }], [
      for key in ["APP_DATABASE_PASSWORD", "DEMO_SELLER_SUB", "DEMO_PARTNER_SUB", "DEMO_ADMIN_SUB"] :
      { name = key, valueFrom = "${local.secret_arn}:${key}::" }
    ])
  }])
}

resource "aws_ecs_service" "demo" {
  count                             = local.runtime_count
  name                              = "kiranapulse-demo"
  cluster                           = aws_ecs_cluster.demo[0].id
  task_definition                   = aws_ecs_task_definition.demo[0].arn
  desired_count                     = var.demo_task_count
  launch_type                       = "FARGATE"
  health_check_grace_period_seconds = 90

  deployment_circuit_breaker {
    enable   = true
    rollback = true
  }
  network_configuration {
    subnets          = [for subnet in aws_subnet.egress : subnet.id]
    security_groups  = [aws_security_group.task[0].id]
    assign_public_ip = true
  }
  load_balancer {
    target_group_arn = aws_lb_target_group.web[0].arn
    container_name   = "web"
    container_port   = 3000
  }
  depends_on = [aws_iam_role_policy.execution_secrets, aws_iam_role_policy_attachment.execution, aws_secretsmanager_secret_version.demo, aws_lb_listener.web]
}

output "bootstrap_task" {
  value = local.runtime_enabled ? aws_ecs_task_definition.bootstrap[0].arn : null
}
