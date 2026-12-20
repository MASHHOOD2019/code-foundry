// Author: Mashhood Ali
// Day 43 - Hashed timer wheel demo and checks.
//
// Build and run:
//   g++ -std=c++17 -Wall -Wextra -O2 main.cpp -o timer_wheel_demo
//   ./timer_wheel_demo

#include <algorithm>
#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <random>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

#include "timer_wheel.hpp"

namespace {

void check(bool condition, const std::string& what) {
    if (!condition) {
        std::cerr << "FAILED: " << what << '\n';
        std::exit(1);
    }
}

void basic_order_and_cancel() {
    TimerWheel wheel(8);
    std::vector<std::string> fired;
    wheel.schedule(3, [&] { fired.push_back("c"); });
    wheel.schedule(1, [&] { fired.push_back("a"); });
    const auto cancelled =
        wheel.schedule(2, [&] { fired.push_back("never"); });
    wheel.schedule(1, [&] { fired.push_back("b"); });  // same tick as a

    check(wheel.pending() == 4, "four timers pending");
    check(wheel.cancel(cancelled), "cancel of pending timer succeeds");
    check(!wheel.cancel(cancelled), "second cancel returns false");
    check(!wheel.cancel(999999), "cancel of unknown id returns false");

    check(wheel.advance(1) == 2, "two timers fire at tick 1");
    check((fired == std::vector<std::string>{"a", "b"}),
          "same-deadline timers fire FIFO");
    check(wheel.advance(5) == 1, "one timer fires by tick 6");
    check((fired == std::vector<std::string>{"a", "b", "c"}),
          "deadline order across ticks");
    check(wheel.now() == 6, "clock advanced to 6");
    check(wheel.pending() == 0, "nothing left pending");
    std::cout << "basic order, FIFO and cancel checks passed\n";
}

void wraparound_and_zero_delay() {
    // A wheel of 8 with delays far beyond one turn: deadlines,
    // not bucket position, decide firing.
    TimerWheel wheel(8);
    std::vector<std::uint64_t> fired_at;
    for (std::uint64_t delay : {0ULL, 8ULL, 9ULL, 64ULL, 100ULL}) {
        wheel.schedule(delay,
                       [&, delay] { fired_at.push_back(delay); });
    }
    check(wheel.advance(0) == 1, "zero-delay timer fires on advance(0)");
    check(wheel.advance(100) == 4, "wrapped timers all fire");
    check((fired_at ==
           std::vector<std::uint64_t>{0ULL, 8ULL, 9ULL, 64ULL, 100ULL}),
          "wraparound deadlines fire in order");
    // Empty wheel: a huge jump must not step tick by tick.
    check(wheel.advance(1000000000ULL) == 0, "empty advance fires none");
    check(wheel.now() == 1000000100ULL, "empty advance jumps the clock");
    std::cout << "wraparound and zero-delay checks passed\n";
}

void callbacks_can_schedule_and_cancel() {
    TimerWheel wheel(16);
    std::vector<std::string> fired;
    TimerWheel::TimerId victim = 0;
    wheel.schedule(5, [&] {
        fired.push_back("first");
        // Cancel a same-tick timer that has not fired yet, and
        // schedule a zero-delay timer that fires in this advance.
        check(wheel.cancel(victim), "callback cancels same-tick timer");
        wheel.schedule(0, [&] { fired.push_back("chained"); });
        wheel.schedule(2, [&] { fired.push_back("later"); });
    });
    victim = wheel.schedule(5, [&] { fired.push_back("victim"); });

    check(wheel.advance(10) == 3, "first, chained and later fire");
    check((fired ==
           std::vector<std::string>{"first", "chained", "later"}),
          "callback scheduling and cancelling behave");
    std::cout << "re-entrant callback checks passed\n";
}

void invalid_input_rejected() {
    bool threw = false;
    try {
        TimerWheel bad(0);
    } catch (const std::invalid_argument&) {
        threw = true;
    }
    check(threw, "wheel size 0 rejected");

    TimerWheel wheel(4);
    threw = false;
    try {
        wheel.schedule(1, TimerWheel::Callback{});
    } catch (const std::invalid_argument&) {
        threw = true;
    }
    check(threw, "empty callback rejected");
    check(wheel.pending() == 0, "rejected schedule leaves nothing pending");
    std::cout << "invalid input checks passed\n";
}

// Differential test: random delays and cancels on a small wheel
// (so wraparound is constant), checked against a naive model
// that sorts by (deadline, schedule order) - the order a
// priority queue would produce, at O(log n) per operation.
void randomized_against_naive_model() {
    constexpr int kTimers = 20000;
    TimerWheel wheel(64);
    std::mt19937_64 rng(20261220ULL);
    std::uniform_int_distribution<std::uint64_t> delay_dist(0, 5000);
    std::uniform_int_distribution<int> cancel_dist(0, 3);

    struct Model {
        std::uint64_t deadline;
        std::uint64_t sequence;
        bool cancelled;
    };
    std::vector<Model> model;
    model.reserve(kTimers);
    std::vector<std::pair<std::uint64_t, std::uint64_t>> fired;  // (deadline, seq)

    for (int i = 0; i < kTimers; ++i) {
        const std::uint64_t delay = delay_dist(rng);
        const auto sequence = static_cast<std::uint64_t>(i);
        const auto id = wheel.schedule(delay, [&, delay, sequence] {
            fired.emplace_back(delay, sequence);
        });
        const bool cancelled = cancel_dist(rng) == 0;
        if (cancelled) {
            check(wheel.cancel(id), "random cancel succeeds");
        }
        model.push_back(Model{delay, sequence, cancelled});
    }

    std::vector<std::pair<std::uint64_t, std::uint64_t>> expected;
    for (const Model& m : model) {
        if (!m.cancelled) {
            expected.emplace_back(m.deadline, m.sequence);
        }
    }
    std::sort(expected.begin(), expected.end());
    check(wheel.pending() == expected.size(),
          "pending count matches the model");

    // Advance in uneven steps, like a real event loop would.
    std::size_t total_fired = 0;
    while (wheel.now() < 5000) {
        total_fired += wheel.advance(137);
    }
    check(total_fired == expected.size(), "every live timer fired once");
    check(fired == expected,
          "firing order matches (deadline, schedule order) exactly");
    check(wheel.pending() == 0, "wheel empty after the run");
    std::cout << "randomized check passed: " << kTimers
              << " timers on a 64-bucket wheel, " << expected.size()
              << " fired in exact deadline order\n";
}

}  // namespace

int main() {
    basic_order_and_cancel();
    wraparound_and_zero_delay();
    callbacks_can_schedule_and_cancel();
    invalid_input_rejected();
    randomized_against_naive_model();
    std::cout << "All timer wheel checks passed.\n";
    return 0;
}
