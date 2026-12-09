group "default" {
  targets = ["api"]
}

target "base" {
  context    = "."
  dockerfile = "common/Dockerfile.base"
  tags       = ["mathlogic-verificator-base:latest"]
}

target "service" {
  context    = "."
  dockerfile = "common/Dockerfile.service"
  contexts = {
    base = "target:base"
  }
}

target "api" {
  inherits = ["service"]
  tags     = ["mathlogic-verificator-api:latest"]
  args = {
    SERVICE_NAME = "api"
  }
}
