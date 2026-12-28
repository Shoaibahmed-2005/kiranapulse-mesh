variable "enable_demo_builder" {
  type    = bool
  default = false
}

resource "aws_cloudwatch_log_group" "build" {
  count             = var.enable_demo_builder ? 1 : 0
  name              = "/aws/codebuild/kiranapulse-images"
  retention_in_days = 7
}

resource "aws_iam_role" "build" {
  count = var.enable_demo_builder ? 1 : 0
  name  = "kiranapulse-image-builder"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow", Action = "sts:AssumeRole", Principal = { Service = "codebuild.amazonaws.com" }
    }]
  })
}

resource "aws_iam_role_policy" "build" {
  count = var.enable_demo_builder ? 1 : 0
  role  = aws_iam_role.build[0].id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      { Effect = "Allow", Action = "ecr:GetAuthorizationToken", Resource = "*" },
      {
        Effect = "Allow"
        Action = [
          "ecr:BatchCheckLayerAvailability", "ecr:InitiateLayerUpload", "ecr:UploadLayerPart",
          "ecr:CompleteLayerUpload", "ecr:PutImage", "ecr:BatchGetImage", "ecr:GetDownloadUrlForLayer"
        ]
        Resource = [for repository in aws_ecr_repository.app : repository.arn]
      },
      {
        Effect   = "Allow"
        Action   = ["logs:CreateLogStream", "logs:PutLogEvents"]
        Resource = "${aws_cloudwatch_log_group.build[0].arn}:*"
      },
    ]
  })
}

resource "aws_codebuild_project" "images" {
  count         = var.enable_demo_builder ? 1 : 0
  name          = "kiranapulse-images"
  service_role  = aws_iam_role.build[0].arn
  build_timeout = 15

  artifacts {
    type = "NO_ARTIFACTS"
  }

  environment {
    compute_type    = "BUILD_GENERAL1_SMALL"
    image           = "aws/codebuild/standard:7.0"
    type            = "LINUX_CONTAINER"
    privileged_mode = true
    environment_variable {
      name  = "ECR_BASE"
      value = split("/kiranapulse/", aws_ecr_repository.app["api"].repository_url)[0]
    }
  }

  source {
    type = "NO_SOURCE"
    buildspec = yamlencode({
      version = 0.2
      phases = {
        pre_build = {
          commands = [
            "test -n \"$BUILD_COMMIT\" && printf '%s' \"$BUILD_COMMIT\" | grep -Eq '^[0-9a-f]{40}$'",
            "git init source && git -C source fetch --depth 1 https://github.com/Shoaibahmed-2005/kiranapulse-mesh.git \"$BUILD_COMMIT\"",
            "git -C source checkout --detach FETCH_HEAD && test \"$(git -C source rev-parse HEAD)\" = \"$BUILD_COMMIT\"",
            "aws ecr get-login-password --region ap-south-1 | docker login --username AWS --password-stdin \"$ECR_BASE\""
          ]
        }
        build = {
          commands = [
            "docker build -f source/apps/api/Dockerfile -t \"$ECR_BASE/kiranapulse/api:$BUILD_COMMIT\" source",
            "docker build -t \"$ECR_BASE/kiranapulse/web:$BUILD_COMMIT\" source/apps/web",
            "docker push \"$ECR_BASE/kiranapulse/api:$BUILD_COMMIT\"",
            "docker push \"$ECR_BASE/kiranapulse/web:$BUILD_COMMIT\""
          ]
        }
      }
    })
  }

  logs_config {
    cloudwatch_logs {
      group_name = aws_cloudwatch_log_group.build[0].name
    }
  }

  depends_on = [aws_iam_role_policy.build]
}
