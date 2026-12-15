package com.example.shop.customers;

@RestController
@RequestMapping("/api/v1/customers")
public class CustomerController {

    /** Returns the profile of one customer. */
    @GetMapping("/{customerId}")
    public CustomerProfile getCustomerById(@PathVariable Long customerId) {
        return customers.get(customerId);
    }

    /** Registers a new customer account. */
    @PostMapping
    public CustomerProfile createCustomer(@RequestBody NewCustomer body) {
        return customers.create(body);
    }

    /** Updates contact details of a customer. */
    @PutMapping("/{customerId}")
    public CustomerProfile updateCustomer(@PathVariable Long customerId, @RequestBody NewCustomer body) {
        return customers.update(customerId, body);
    }

    /** Searches customers by name, email or phone number. */
    @PostMapping("/search")
    public List<CustomerProfile> searchCustomers(@RequestBody CustomerQuery query) {
        return customers.search(query);
    }

    /** Lists the saved delivery addresses of a customer. */
    @GetMapping("/{customerId}/addresses")
    public List<Address> listAddresses(@PathVariable Long customerId) {
        return addresses.of(customerId);
    }

    /** Adds a delivery address to a customer. */
    @PostMapping("/{customerId}/addresses")
    public Address addAddress(@PathVariable Long customerId, @RequestBody Address address) {
        return addresses.add(customerId, address);
    }
}

record CustomerProfile(Long customerId, String firstName, String lastName, String email, String phone) {}
record NewCustomer(String firstName, String lastName, String email, String phone) {}
record CustomerQuery(String name, String email, String phone) {}
record Address(String line1, String line2, String city, String postcode, String country) {}
