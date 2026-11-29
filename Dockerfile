FROM linshengmu/videoparse:latest

# 或者从源码构建（备用）
# FROM golang:1.21-alpine AS builder
# WORKDIR /app
# COPY . .
# RUN go build -o videoparse .

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD wget --no-verbose --tries=1 --spider http://localhost:8080/ || exit 1

CMD ["./videoparse"]
