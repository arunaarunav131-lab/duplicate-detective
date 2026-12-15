package com.example.shop.orders;

record OrderResponse(Long orderId, Long customerId, String status, List<OrderLine> lines, BigDecimal totalAmount, Instant createdAt) {}
record CreateOrderRequest(Long customerId, List<OrderLine> lines, String shippingAddress, String couponCode) {}
record OrderLine(String sku, int quantity, BigDecimal price) {}
