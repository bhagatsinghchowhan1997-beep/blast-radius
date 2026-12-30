# Availability SLO: 99.5% of payments get a definitive answer over 30 days.
# Burn-rate alerting: page only when both a long and a short window burn too fast.

locals {
  error_budget = 0.005
  burn = {
    fast = { rate = 14.4, long = 3600, short = 300 }  # 2% of the monthly budget in 1 hour
    slow = { rate = 6, long = 21600, short = 1800 }   # 5% of the monthly budget in 6 hours
  }
  windows = merge([
    for speed, b in local.burn : {
      "${speed}-long"  = { period = b.long, threshold = b.rate * local.error_budget }
      "${speed}-short" = { period = b.short, threshold = b.rate * local.error_budget }
    }
  ]...)
}

resource "aws_sns_topic" "alerts" {
  name = "${var.name}-alerts"
}

resource "aws_cloudwatch_metric_alarm" "burn_window" {
  for_each            = local.windows
  alarm_name          = "${var.name}-burn-${each.key}"
  comparison_operator = "GreaterThanThreshold"
  threshold           = each.value.threshold
  evaluation_periods  = 1
  treat_missing_data  = "notBreaching"

  # Throttled requests never reach the code, so they are added from Lambda's own metric.
  metric_query {
    id          = "ratio"
    expression  = "(FILL(bad,0) + FILL(throttled,0)) / (FILL(total,0) + FILL(throttled,0))"
    return_data = true
  }
  metric_query {
    id = "bad"
    metric {
      namespace   = "BlastRadius"
      metric_name = "Bad"
      dimensions  = { Service = "payments" }
      period      = each.value.period
      stat        = "Sum"
    }
  }
  metric_query {
    id = "total"
    metric {
      namespace   = "BlastRadius"
      metric_name = "Requests"
      dimensions  = { Service = "payments" }
      period      = each.value.period
      stat        = "Sum"
    }
  }
  metric_query {
    id = "throttled"
    metric {
      namespace   = "AWS/Lambda"
      metric_name = "Throttles"
      dimensions  = { FunctionName = aws_lambda_function.api.function_name }
      period      = each.value.period
      stat        = "Sum"
    }
  }
}

resource "aws_cloudwatch_composite_alarm" "burn" {
  for_each      = local.burn
  alarm_name    = "${var.name}-slo-${each.key}-burn"
  alarm_rule    = "ALARM(\"${var.name}-burn-${each.key}-long\") AND ALARM(\"${var.name}-burn-${each.key}-short\")"
  alarm_actions = [aws_sns_topic.alerts.arn]
  ok_actions = [aws_sns_topic.alerts.arn]
  depends_on    = [aws_cloudwatch_metric_alarm.burn_window]
}

# Latency SLO: 95% of payments answered within 1 second.
resource "aws_cloudwatch_metric_alarm" "latency" {
  alarm_name          = "${var.name}-latency-p95"
  namespace           = "BlastRadius"
  metric_name         = "LatencyMs"
  dimensions          = { Service = "payments" }
  extended_statistic  = "p95"
  period              = 300
  evaluation_periods  = 3
  threshold           = 1000
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alerts.arn]
  ok_actions = [aws_sns_topic.alerts.arn]
}
