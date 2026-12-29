locals {
  gateway_count = var.enable_demo_edge && var.demo_https_provider == "api-gateway" ? 1 : 0
}

resource "aws_security_group" "gateway" {
  count       = local.gateway_count
  name        = "kiranapulse-gateway"
  description = "API Gateway private connection to the KiranaPulse load balancer"
  vpc_id      = one(aws_vpc.demo[*].id)
}

resource "aws_vpc_security_group_egress_rule" "gateway_to_origin" {
  count                        = local.gateway_count
  security_group_id            = aws_security_group.gateway[0].id
  referenced_security_group_id = aws_security_group.load_balancer[0].id
  ip_protocol                  = "tcp"
  from_port                    = 80
  to_port                      = 80
}

resource "aws_vpc_security_group_ingress_rule" "origin_from_gateway" {
  count                        = local.gateway_count
  security_group_id            = aws_security_group.load_balancer[0].id
  referenced_security_group_id = aws_security_group.gateway[0].id
  ip_protocol                  = "tcp"
  from_port                    = 80
  to_port                      = 80
}

resource "aws_apigatewayv2_vpc_link" "demo" {
  count              = local.gateway_count
  name               = "kiranapulse-demo"
  subnet_ids         = [for subnet in aws_subnet.private : subnet.id]
  security_group_ids = [aws_security_group.gateway[0].id]
}

resource "aws_apigatewayv2_api" "demo" {
  count         = local.gateway_count
  name          = "kiranapulse-demo"
  protocol_type = "HTTP"
}

resource "aws_apigatewayv2_integration" "demo" {
  count                  = local.gateway_count
  api_id                 = aws_apigatewayv2_api.demo[0].id
  integration_type       = "HTTP_PROXY"
  integration_method     = "ANY"
  integration_uri        = aws_lb_listener.web[0].arn
  connection_type        = "VPC_LINK"
  connection_id          = aws_apigatewayv2_vpc_link.demo[0].id
  payload_format_version = "1.0"
  request_parameters     = { "overwrite:path" = "$request.path" }
}

resource "aws_apigatewayv2_route" "demo" {
  count     = local.gateway_count
  api_id    = aws_apigatewayv2_api.demo[0].id
  route_key = "$default"
  target    = "integrations/${aws_apigatewayv2_integration.demo[0].id}"
}

resource "aws_apigatewayv2_stage" "demo" {
  count       = local.gateway_count
  api_id      = aws_apigatewayv2_api.demo[0].id
  name        = "$default"
  auto_deploy = true
  default_route_settings {
    throttling_burst_limit = 80
    throttling_rate_limit  = 40
  }
}
