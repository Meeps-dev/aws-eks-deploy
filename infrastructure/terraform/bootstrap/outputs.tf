output "bucket_name" {
  value = aws_s3_bucket.state.id
}

output "bucket_region" {
  value = var.aws_region
}
