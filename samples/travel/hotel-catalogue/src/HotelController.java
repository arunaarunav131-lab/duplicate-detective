package com.example.travel.hotels;

@RestController
public class HotelController {

    /** Searches hotels in a city with free rooms on the given dates. */
    @GetMapping("/hotels")
    public List<Hotel> searchHotels(@RequestParam String city, @RequestParam LocalDate checkIn, @RequestParam LocalDate checkOut) {
        return hotels.search(city, checkIn, checkOut);
    }

    /** Returns one hotel with its facilities. */
    @GetMapping("/hotels/{hotelId}")
    public Hotel getHotel(@PathVariable String hotelId) {
        return hotels.get(hotelId);
    }

    /** Lists guest reviews of a hotel. */
    @GetMapping("/hotels/{hotelId}/reviews")
    public List<Review> getReviews(@PathVariable String hotelId) {
        return reviews.of(hotelId);
    }

    /** Submits a review for a hotel after a stay. */
    @PostMapping("/hotels/{hotelId}/reviews")
    public Review submitReview(@PathVariable String hotelId, @RequestBody Review review) {
        return reviews.add(hotelId, review);
    }
}

class Hotel {
    private String hotelId;
    private String name;
    private String city;
    private int stars;
    private List<String> facilities;
}

class Review {
    private String guestId;
    private int rating;
    private String comment;
}
