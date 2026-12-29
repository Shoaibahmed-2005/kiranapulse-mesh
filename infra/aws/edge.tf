variable "enable_demo_edge" {
  type    = bool
  default = false
}

variable "demo_https_provider" {
  type    = string
  default = "cloudfront"
  validation {
    condition     = contains(["cloudfront", "api-gateway"], var.demo_https_provider)
    error_message = "Choose cloudfront or api-gateway."
  }
}

locals {
  demo_origin = !var.enable_demo_edge ? null : (
    var.demo_https_provider == "cloudfront"
    ? "https://${one(aws_cloudfront_distribution.demo[*].domain_name)}"
    : one(aws_apigatewayv2_api.demo[*].api_endpoint)
  )
}

data "aws_ec2_managed_prefix_list" "cloudfront" {
  count = var.enable_demo_edge ? 1 : 0
  name  = "com.amazonaws.global.cloudfront.origin-facing"
}

resource "aws_security_group" "load_balancer" {
  count       = var.enable_demo_edge ? 1 : 0
  name        = "kiranapulse-origin"
  description = "Internal KiranaPulse application load balancer"
  vpc_id      = one(aws_vpc.demo[*].id)
}

resource "aws_vpc_security_group_ingress_rule" "cloudfront_to_origin" {
  count             = var.enable_demo_edge ? 1 : 0
  security_group_id = aws_security_group.load_balancer[0].id
  prefix_list_id    = data.aws_ec2_managed_prefix_list.cloudfront[0].id
  ip_protocol       = "tcp"
  from_port         = 80
  to_port           = 80
}

resource "aws_vpc_security_group_egress_rule" "origin_to_web" {
  count                        = var.enable_demo_edge ? 1 : 0
  security_group_id            = aws_security_group.load_balancer[0].id
  referenced_security_group_id = aws_security_group.task[0].id
  ip_protocol                  = "tcp"
  from_port                    = 3000
  to_port                      = 3000
}

resource "aws_vpc_security_group_ingress_rule" "web_from_origin" {
  count                        = var.enable_demo_edge ? 1 : 0
  security_group_id            = aws_security_group.task[0].id
  referenced_security_group_id = aws_security_group.load_balancer[0].id
  ip_protocol                  = "tcp"
  from_port                    = 3000
  to_port                      = 3000
}

resource "aws_lb" "demo" {
  count              = var.enable_demo_edge ? 1 : 0
  name               = "kiranapulse-demo"
  internal           = true
  load_balancer_type = "application"
  subnets            = [for subnet in aws_subnet.private : subnet.id]
  security_groups    = [aws_security_group.load_balancer[0].id]
}

resource "aws_lb_target_group" "web" {
  count       = var.enable_demo_edge ? 1 : 0
  name        = "kiranapulse-web"
  port        = 3000
  protocol    = "HTTP"
  target_type = "ip"
  vpc_id      = one(aws_vpc.demo[*].id)

  health_check {
    path                = "/"
    healthy_threshold   = 2
    unhealthy_threshold = 2
  }
}

resource "aws_lb_listener" "web" {
  count             = var.enable_demo_edge ? 1 : 0
  load_balancer_arn = aws_lb.demo[0].arn
  port              = 80
  protocol          = "HTTP"
  default_action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.web[0].arn
  }
}

resource "aws_cloudfront_vpc_origin" "app" {
  count = var.enable_demo_edge ? 1 : 0
  vpc_origin_endpoint_config {
    name                   = "kiranapulse-origin"
    arn                    = aws_lb.demo[0].arn
    http_port              = 80
    https_port             = 443
    origin_protocol_policy = "http-only"
    origin_ssl_protocols {
      items    = ["TLSv1.2"]
      quantity = 1
    }
  }
  depends_on = [aws_internet_gateway.demo, aws_lb_listener.web, aws_vpc_security_group_ingress_rule.cloudfront_to_origin]
}

data "aws_cloudfront_cache_policy" "dynamic" {
  count = var.enable_demo_edge ? 1 : 0
  name  = "Managed-CachingDisabled"
}

data "aws_cloudfront_origin_request_policy" "dynamic" {
  count = var.enable_demo_edge ? 1 : 0
  name  = "Managed-AllViewerExceptHostHeader"
}

resource "aws_cloudfront_distribution" "demo" {
  count       = var.enable_demo_edge && var.demo_https_provider == "cloudfront" ? 1 : 0
  enabled     = true
  comment     = "KiranaPulse demo"
  price_class = "PriceClass_All"
  origin {
    domain_name = aws_lb.demo[0].dns_name
    origin_id   = "private-web"
    vpc_origin_config {
      vpc_origin_id = aws_cloudfront_vpc_origin.app[0].id
    }
  }

  default_cache_behavior {
    target_origin_id         = "private-web"
    viewer_protocol_policy   = "redirect-to-https"
    allowed_methods          = ["GET", "HEAD", "OPTIONS", "PUT", "POST", "PATCH", "DELETE"]
    cached_methods           = ["GET", "HEAD"]
    cache_policy_id          = data.aws_cloudfront_cache_policy.dynamic[0].id
    origin_request_policy_id = data.aws_cloudfront_origin_request_policy.dynamic[0].id
    compress                 = true
  }

  restrictions {
    geo_restriction {
      restriction_type = "none"
    }
  }
  viewer_certificate {
    cloudfront_default_certificate = true
  }
}

output "demo_url" {
  value = local.demo_origin
}
