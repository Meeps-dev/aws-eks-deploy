variable "queue_name" {
  type = string
}

resource "aws_sqs_queue" "dlq" {
  name                      = "${var.queue_name}-dlq"
  fifo_queue                = false
  message_retention_seconds = 1209600
  sqs_managed_sse_enabled   = true
}

resource "aws_sqs_queue" "welcome_email" {
  name                       = var.queue_name
  fifo_queue                 = false
  visibility_timeout_seconds = 60
  receive_wait_time_seconds  = 20
  message_retention_seconds  = 345600
  sqs_managed_sse_enabled    = true

  redrive_policy = jsonencode({
    deadLetterTargetArn = aws_sqs_queue.dlq.arn
    maxReceiveCount     = 5
  })
}

resource "aws_sqs_queue_redrive_allow_policy" "dlq" {
  queue_url = aws_sqs_queue.dlq.id

  redrive_allow_policy = jsonencode({
    redrivePermission = "byQueue"
    sourceQueueArns   = [aws_sqs_queue.welcome_email.arn]
  })
}

resource "aws_sqs_queue_policy" "tls" {
  for_each = {
    source = aws_sqs_queue.welcome_email
    dlq    = aws_sqs_queue.dlq
  }

  queue_url = each.value.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Sid       = "DenyInsecureTransport"
      Effect    = "Deny"
      Principal = "*"
      Action    = "sqs:*"
      Resource  = each.value.arn
      Condition = {
        Bool = {
          "aws:SecureTransport" = "false"
        }
      }
    }]
  })
}

output "welcome_email_queue_url" {
  value = aws_sqs_queue.welcome_email.id
}

output "welcome_email_queue_arn" {
  value = aws_sqs_queue.welcome_email.arn
}

output "dlq_arn" {
  value = aws_sqs_queue.dlq.arn
}
