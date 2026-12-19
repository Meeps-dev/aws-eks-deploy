output "certificate_arn" {
  value = aws_acm_certificate.this.arn
}

output "validation_records" {
  value = [
    for record in aws_acm_certificate.this.domain_validation_options : {
      name  = record.resource_record_name
      type  = record.resource_record_type
      value = record.resource_record_value
    }
  ]
}
