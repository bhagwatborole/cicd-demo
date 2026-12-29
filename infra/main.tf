terraform {
  required_version = ">= 1.9"
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 6.0" }
  }
  backend "s3" {
    key          = "cicd-demo/terraform.tfstate"
    encrypt      = true
  }
}

provider "aws" { region = var.region }

variable "region" { default = "ap-south-1" }
variable "state_bucket" {
  description = "S3 bucket name for Terraform state"
  type        = string
  default     = "cicd-demo-state-595786915143"
}
variable "github_sub_prefix" {
  description = "From repo Settings > Actions > OIDC, e.g. repo:name@123/cicd-demo@456"
  type        = string
}

data "aws_ssm_parameter" "ami" {
  name = "/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64"
}
data "aws_vpc" "default" { default = true }

resource "aws_ecr_repository" "app" {
  name         = "cicd-demo"
  force_delete = true
  image_scanning_configuration { scan_on_push = true }
}

resource "aws_cloudwatch_log_group" "app" {
  name              = "/cicd-demo/app"
  retention_in_days = 7
}

resource "aws_security_group" "web" {
  name   = "cicd-demo-web"
  vpc_id = data.aws_vpc.default.id
  ingress {
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_iam_role" "ec2" {
  name = "cicd-demo-ec2"
  assume_role_policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Action = "sts:AssumeRole", Principal = { Service = "ec2.amazonaws.com" } }]
  })
}

resource "aws_iam_role_policy_attachment" "ec2" {
  for_each   = toset(["AmazonSSMManagedInstanceCore", "AmazonEC2ContainerRegistryReadOnly", "CloudWatchAgentServerPolicy"])
  role       = aws_iam_role.ec2.name
  policy_arn = "arn:aws:iam::aws:policy/${each.key}"
}

resource "aws_iam_instance_profile" "ec2" {
  name = "cicd-demo-ec2"
  role = aws_iam_role.ec2.name
}

resource "aws_instance" "k3s" {
  ami                         = data.aws_ssm_parameter.ami.value
  instance_type               = "t3.small"
  vpc_security_group_ids      = [aws_security_group.web.id]
  iam_instance_profile        = aws_iam_instance_profile.ec2.name
  associate_public_ip_address = true
  user_data                   = file("${path.module}/userdata.sh")
  credit_specification { cpu_credits = "standard" }
  metadata_options { http_tokens = "required" }
  root_block_device {
    volume_size = 30
    encrypted   = true
  }
  lifecycle { ignore_changes = [ami] }
  depends_on = [aws_cloudwatch_log_group.app]
  tags       = { Name = "cicd-demo" }
}

resource "aws_cloudwatch_log_metric_filter" "errors" {
  name           = "app-errors"
  log_group_name = aws_cloudwatch_log_group.app.name
  pattern        = "ERROR"
  metric_transformation {
    name      = "AppErrors"
    namespace = "CicdDemo"
    value     = "1"
  }
}

resource "aws_cloudwatch_metric_alarm" "errors" {
  alarm_name          = "cicd-demo-app-errors"
  namespace           = "CicdDemo"
  metric_name         = "AppErrors"
  statistic           = "Sum"
  period              = 60
  evaluation_periods  = 1
  threshold           = 1
  comparison_operator = "GreaterThanOrEqualToThreshold"
  treat_missing_data  = "notBreaching"
}

resource "aws_iam_openid_connect_provider" "github" {
  url            = "https://token.actions.githubusercontent.com"
  client_id_list = ["sts.amazonaws.com"]
}

resource "aws_iam_role" "deploy" {
  name = "cicd-demo-github"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = "sts:AssumeRoleWithWebIdentity"
      Principal = { Federated = aws_iam_openid_connect_provider.github.arn }
      Condition = {
        StringEquals = {
          "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com"
        }
        StringLike = {
          "token.actions.githubusercontent.com:sub" = "repo:bhagwatborole*cicd-demo*:ref:refs/heads/main"
        }
      }
    }]
  })
}

resource "aws_iam_role_policy" "deploy" {
  role = aws_iam_role.deploy.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      # ECR
      { Effect = "Allow", Action = ["ecr:GetAuthorizationToken", "ssm:GetCommandInvocation"], Resource = "*" },
      { Effect = "Allow", Resource = aws_ecr_repository.app.arn, Action = [
        "ecr:BatchCheckLayerAvailability", "ecr:InitiateLayerUpload", "ecr:UploadLayerPart",
        "ecr:CompleteLayerUpload", "ecr:PutImage", "ecr:BatchGetImage",
        "ecr:DescribeImages", "ecr:DescribeImageScanFindings"] },
      # SSM
      { Effect = "Allow", Action = "ssm:SendCommand", Resource = [
        aws_instance.k3s.arn, "arn:aws:ssm:${var.region}::document/AWS-RunShellScript"] },
      # Terraform state bucket
      { Effect = "Allow", Action = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject", "s3:ListBucket"],
        Resource = ["arn:aws:s3:::${var.state_bucket}", "arn:aws:s3:::${var.state_bucket}/*"] },
      # Terraform — EC2, ECR, IAM, CloudWatch, SSM reads
      { Effect = "Allow", Action = [
        "ec2:*", "ecr:*",
        "iam:GetRole", "iam:CreateRole", "iam:DeleteRole", "iam:UpdateRole",
        "iam:GetRolePolicy", "iam:PutRolePolicy", "iam:DeleteRolePolicy",
        "iam:AttachRolePolicy", "iam:DetachRolePolicy",
        "iam:GetInstanceProfile", "iam:CreateInstanceProfile", "iam:DeleteInstanceProfile",
        "iam:AddRoleToInstanceProfile", "iam:RemoveRoleFromInstanceProfile",
        "iam:GetOpenIDConnectProvider", "iam:CreateOpenIDConnectProvider", "iam:DeleteOpenIDConnectProvider",
        "iam:TagOpenIDConnectProvider", "iam:UpdateOpenIDConnectProviderThumbprint",
        "iam:PassRole", "iam:ListRolePolicies", "iam:ListAttachedRolePolicies", "iam:ListInstanceProfilesForRole",
        "logs:*", "cloudwatch:*",
        "ssm:GetParameter"
      ], Resource = "*" }
    ]
  })
}

output "AWS_ROLE_ARN" { value = aws_iam_role.deploy.arn }
output "INSTANCE_ID" { value = aws_instance.k3s.id }
output "APP_URL" { value = "http://${aws_instance.k3s.public_ip}" }
