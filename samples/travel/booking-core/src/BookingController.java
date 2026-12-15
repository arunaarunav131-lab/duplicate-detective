package com.example.travel.booking;

@RestController
@RequestMapping("/bookings")
public class BookingController {

    /** Returns the details of one booking. */
    @GetMapping("/{bookingId}")
    public BookingDto getBooking(@PathVariable String bookingId) {
        return service.get(bookingId);
    }

    /** Books a room for the given dates. */
    @PostMapping
    public BookingDto bookRoom(@RequestBody BookingRequest request) {
        return service.book(request);
    }

    /** Moves a booking to other dates. */
    @RequestMapping(value = "/{bookingId}/dates", method = RequestMethod.PUT)
    public BookingDto changeDates(@PathVariable String bookingId, @RequestParam LocalDate checkIn, @RequestParam LocalDate checkOut) {
        return service.move(bookingId, checkIn, checkOut);
    }

    /** Cancels a booking and applies the cancellation fee. */
    @DeleteMapping("/{bookingId}")
    public void cancelBooking(@PathVariable String bookingId) {
        service.cancel(bookingId);
    }

    /** Lists upcoming and past bookings of a guest. */
    @GetMapping
    public List<BookingDto> bookingsForGuest(@RequestParam String guestId) {
        return service.forGuest(guestId);
    }
}

record BookingDto(String bookingId, String guestId, String hotelId, String roomType, LocalDate checkIn, LocalDate checkOut, String status) {}
record BookingRequest(String guestId, String hotelId, String roomType, LocalDate checkIn, LocalDate checkOut) {}
