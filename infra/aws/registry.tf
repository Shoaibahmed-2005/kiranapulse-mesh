variable "enable_demo_registries" {
  type    = bool
  default = false
}

resource "aws_ecr_repository" "app" {
  for_each             = var.enable_demo_registries ? toset(["web", "api"]) : toset([])
  name                 = "kiranapulse/${each.key}"
  image_tag_mutability = "IMMUTABLE"

  image_scanning_configuration {
    scan_on_push = true
  }
}

output "image_repositories" {
  value = { for name, repo in aws_ecr_repository.app : name => repo.repository_url }
}
