locals {
  foundation_provider_tags = {
    Project     = "meeps-gitops"
    Environment = "dev"
    Repository  = "aws-eks-deploy"
    ManagedBy   = "Terraform"
  }
}

provider "aws" {
  region              = var.aws_region
  allowed_account_ids = [var.expected_aws_account_id]

  default_tags {
    tags = local.foundation_provider_tags
  }
}

provider "aws" {
  alias               = "us_east_1"
  region              = "us-east-1"
  allowed_account_ids = [var.expected_aws_account_id]

  default_tags {
    tags = local.foundation_provider_tags
  }
}
