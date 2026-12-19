variable "aws_region" {
  type    = string
  default = "eu-west-1"
}

variable "expected_aws_account_id" {
  type = string
}

variable "vpc_cidr" {
  type = string
}

variable "availability_zones" {
  type = list(string)
}

variable "public_subnet_cidrs" {
  type = list(string)
}

variable "private_eks_subnet_cidrs" {
  type = list(string)
}

variable "private_rds_subnet_cidrs" {
  type = list(string)
}


variable "cluster_admin_trusted_principal_arn" {
  type = string
}

variable "cluster_endpoint_public_access_cidrs" {
  type = list(string)
}


variable "ses_identity_name" {
  type        = string
  description = "Verified SES sender identity in eu-west-1"

  validation {
    condition = contains([
      "meepschat.live",
      "hello@meepschat.live"
    ], var.ses_identity_name)

    error_message = "Use the verified SocialApp SES identity."
  }
}

variable "ses_from_address" {
  type        = string
  description = "SES From address for sending emails"

  validation {
    condition = contains([
      "meepschat.live",
      "hello@meepschat.live"
    ], var.ses_from_address)

    error_message = "Use the verified SocialApp SES From address."
  }
}

variable "github_oidc_subject" {
  type        = string
  description = "Exact GitHub OIDC subject for the main branch"
}

variable "frontend_domain_name" {
  type        = string
  description = "CloudFront frontend domain"
}

variable "api_domain_name" {
  type        = string
  description = "Application Load Balancer API domain"
}



