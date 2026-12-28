variable "enable_demo_network" {
  type    = bool
  default = false
}

data "aws_availability_zones" "demo" {
  count = var.enable_demo_network ? 1 : 0
  state = "available"
}

locals {
  zones = var.enable_demo_network ? slice(sort(data.aws_availability_zones.demo[0].names), 0, 2) : []
}

resource "aws_vpc" "demo" {
  count                = var.enable_demo_network ? 1 : 0
  cidr_block           = "10.48.0.0/16"
  enable_dns_support   = true
  enable_dns_hostnames = true
  tags                 = { Name = "kiranapulse-demo" }
}

resource "aws_internet_gateway" "demo" {
  count  = var.enable_demo_network ? 1 : 0
  vpc_id = aws_vpc.demo[0].id
  tags   = { Name = "kiranapulse-demo" }
}

resource "aws_subnet" "egress" {
  for_each          = toset(local.zones)
  vpc_id            = aws_vpc.demo[0].id
  availability_zone = each.key
  cidr_block        = cidrsubnet(aws_vpc.demo[0].cidr_block, 8, index(local.zones, each.key))
  tags              = { Name = "kiranapulse-egress-${each.key}" }
}

resource "aws_subnet" "private" {
  for_each          = toset(local.zones)
  vpc_id            = aws_vpc.demo[0].id
  availability_zone = each.key
  cidr_block        = cidrsubnet(aws_vpc.demo[0].cidr_block, 8, index(local.zones, each.key) + 8)
  tags              = { Name = "kiranapulse-private-${each.key}" }
}

resource "aws_route_table" "egress" {
  count  = var.enable_demo_network ? 1 : 0
  vpc_id = aws_vpc.demo[0].id

  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.demo[0].id
  }
}

resource "aws_route_table_association" "egress" {
  for_each       = aws_subnet.egress
  subnet_id      = each.value.id
  route_table_id = aws_route_table.egress[0].id
}

resource "aws_security_group" "task" {
  count       = var.enable_demo_network ? 1 : 0
  name        = "kiranapulse-task"
  description = "KiranaPulse ECS task traffic"
  vpc_id      = aws_vpc.demo[0].id
}

resource "aws_vpc_security_group_egress_rule" "task_https" {
  count             = var.enable_demo_network ? 1 : 0
  security_group_id = aws_security_group.task[0].id
  cidr_ipv4         = "0.0.0.0/0"
  ip_protocol       = "tcp"
  from_port         = 443
  to_port           = 443
}

output "demo_network" {
  value = var.enable_demo_network ? {
    vpc_id                = aws_vpc.demo[0].id
    egress_subnet_ids     = [for subnet in aws_subnet.egress : subnet.id]
    private_subnet_ids    = [for subnet in aws_subnet.private : subnet.id]
    api_security_group_id = aws_security_group.task[0].id
  } : null
}
