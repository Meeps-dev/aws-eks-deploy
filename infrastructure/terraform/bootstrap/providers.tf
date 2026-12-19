provider "aws" {
  region              = var.aws_region
  allowed_account_ids = [var.expected_aws_account_id]

  default_tags {
    tags = {
      Project    = "meeps-gitops"
      Repository = "aws-eks-deploy"
      ManagedBy  = "Terraform"
      Purpose    = "terraform-state"
    }
  }
}
