import java.util.*;
import java.util.stream.*;

/** Java booking engine for the Trekking Management App: capacity checks, waitlist, revenue report. */
public class TrekBookingEngine {

    static class BookingException extends Exception {
        BookingException(String msg) { super(msg); }
    }

    static class Trek {
        final int id; final String name; final int capacity; final double price;
        final List<String> confirmed = new ArrayList<>();
        final Deque<String> waitlist = new ArrayDeque<>();
        Trek(int id, String name, int capacity, double price) {
            this.id = id; this.name = name; this.capacity = capacity; this.price = price;
        }
    }

    private final Map<Integer, Trek> treks = new HashMap<>();

    void addTrek(Trek t) { treks.put(t.id, t); }

    /** Confirms the booking if seats remain, otherwise adds the user to the waitlist. */
    String book(int trekId, String user) throws BookingException {
        Trek t = Optional.ofNullable(treks.get(trekId))
                .orElseThrow(() -> new BookingException("Trek not found: " + trekId));
        if (t.confirmed.contains(user) || t.waitlist.contains(user))
            throw new BookingException(user + " already booked on " + t.name);
        if (t.confirmed.size() < t.capacity) {
            t.confirmed.add(user);
            return user + " CONFIRMED on " + t.name;
        }
        t.waitlist.addLast(user);
        return user + " WAITLISTED on " + t.name + " (position " + t.waitlist.size() + ")";
    }

    /** Cancels a booking and promotes the first waitlisted user automatically. */
    String cancel(int trekId, String user) throws BookingException {
        Trek t = treks.get(trekId);
        if (t == null || !t.confirmed.remove(user))
            throw new BookingException("No confirmed booking for " + user);
        String msg = user + " cancelled " + t.name;
        if (!t.waitlist.isEmpty()) {
            String next = t.waitlist.pollFirst();
            t.confirmed.add(next);
            msg += "; " + next + " promoted from waitlist";
        }
        return msg;
    }

    /** Revenue per trek, highest first, built with the Streams API. */
    void printRevenueReport() {
        System.out.println("--- Revenue Report ---");
        treks.values().stream()
            .sorted(Comparator.comparingDouble((Trek t) -> t.confirmed.size() * t.price).reversed())
            .forEach(t -> System.out.printf("%-18s %d/%d seats  Rs %.2f%n",
                t.name, t.confirmed.size(), t.capacity, t.confirmed.size() * t.price));
        double total = treks.values().stream().mapToDouble(t -> t.confirmed.size() * t.price).sum();
        System.out.printf("Total revenue: Rs %.2f%n", total);
    }

    public static void main(String[] args) {
        TrekBookingEngine engine = new TrekBookingEngine();
        engine.addTrek(new Trek(1, "Sandakphu Trek", 2, 8500));
        engine.addTrek(new Trek(2, "Dzongri Trek", 3, 12000));

        try {
            System.out.println(engine.book(1, "Asha"));
            System.out.println(engine.book(1, "Ravi"));
            System.out.println(engine.book(1, "Meera"));   // waitlisted
            System.out.println(engine.book(2, "Asha"));
            System.out.println(engine.cancel(1, "Ravi"));  // Meera promoted
            System.out.println(engine.book(1, "Asha"));    // duplicate -> exception
        } catch (BookingException e) {
            System.out.println("Error: " + e.getMessage());
        }
        engine.printRevenueReport();
    }
}
