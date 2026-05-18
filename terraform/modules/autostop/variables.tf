variable "name_prefix" {
  type    = string
  default = "devbox"
}

variable "nightly_cron" {
  description = "EventBridge cron (UTC). Default 4am UTC = 8pm PT"
  type        = string
  default     = "cron(0 4 * * ? *)"
}

variable "tag_key" {
  type    = string
  default = "DevboxAutoStop"
}

variable "tag_value" {
  type    = string
  default = "true"
}

variable "idle_cpu_threshold" {
  type    = number
  default = 5.0
}

variable "idle_hours" {
  type    = number
  default = 2
}
