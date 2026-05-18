output "scheduled_lambda_arn" {
  value = aws_lambda_function.stop_scheduled.arn
}

output "idle_lambda_arn" {
  value = aws_lambda_function.stop_idle.arn
}

output "nightly_rule_arn" {
  value = aws_cloudwatch_event_rule.nightly_stop.arn
}
