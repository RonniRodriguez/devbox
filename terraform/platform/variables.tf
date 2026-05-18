variable "aws_region" {
  type    = string
  default = "us-west-2"
}

variable "name_prefix" {
  type    = string
  default = "devbox"
}

variable "nightly_cron" {
  type    = string
  default = "cron(0 4 * * ? *)"
}
