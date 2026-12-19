variable "aws_region" {
  type    = string
  default = "eu-west-1"
}

variable "expected_aws_account_id" {
  type = string

  validation {
    condition     = can(regex("^[0-9]{12}$", var.expected_aws_account_id))
    error_message = "Provide a valid AWS account ID."
  }
}
