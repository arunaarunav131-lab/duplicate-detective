package com.example.shop.orders;

@RestController
@RequestMapping("/api/v1/orders")
public class OrderController {

    /** Returns a single order with its lines and current status. */
    @GetMapping("/{orderId}")
    public ResponseEntity<OrderResponse> getOrder(@PathVariable Long orderId) {
        return ResponseEntity.ok(orders.load(orderId));
    }

    /** Lists the orders of a customer, newest first. */
    @GetMapping
    public List<OrderResponse> listOrders(@RequestParam Long customerId, @RequestParam(defaultValue = "0") int page) {
        return orders.forCustomer(customerId, page);
    }

    /** Places a new order. */
    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public OrderResponse createOrder(@Valid @RequestBody CreateOrderRequest request) {
        return orders.create(request);
    }

    /** Cancels an order that has not shipped yet. */
    @PostMapping("/{orderId}/cancel")
    public OrderResponse cancelOrder(@PathVariable Long orderId, @RequestParam String reason) {
        return orders.cancel(orderId, reason);
    }

    /** Downloads the invoice for an order as a PDF. */
    @GetMapping("/{orderId}/invoice")
    public byte[] downloadInvoice(@PathVariable Long orderId) {
        return invoices.pdf(orderId);
    }

    // @GetMapping("/legacy") removed in v1
}
