// Author: Mashhood Ali
// Day 43 - Hashed timer wheel.
//
// A timer wheel schedules a very large number of timeouts without
// paying a heap operation for each one. It is the structure behind
// connection idle-timeouts and retry timers in event-loop servers:
// a priority queue costs O(log n) to schedule and to cancel, while
// a wheel costs O(1) for both, at the price of tick granularity
// (a timer fires on a tick boundary, never between ticks).
//
// How it works: time here is an abstract tick count that only
// moves when advance() is called, so the caller decides what a
// tick means (1 ms, 10 ms, one event-loop iteration). The wheel
// is a ring of buckets; a timer with deadline d lives in bucket
// d % wheel_size. advance() steps tick by tick and fires every
// timer in the current bucket whose deadline has arrived. A
// timer further out than one full turn of the wheel simply stays
// in its bucket through the earlier turns: its stored deadline
// is what decides firing, so wraparound needs no round counter
// and a delay of any length works with any wheel size. Picking a
// wheel that covers the usual timeout horizon keeps buckets
// short; correctness never depends on it.
//
// Operations (n = pending timers, b = timers in one bucket):
//   schedule(delay, fn)  O(1) average: append to one bucket and
//                        record the node in a hash map by id
//   cancel(id)           O(1) average: the map gives the exact
//                        list node, so removal never scans
//   advance(ticks)       O(ticks + timers inspected in visited
//                        buckets); each timer is inspected once
//                        per wheel turn it survives, which is
//                        why the wheel should cover the horizon
//   pending() / now()    O(1)
//   Memory is O(n + wheel_size).
//
// Semantics worth knowing:
//   - Timers fire in deadline order; timers with the same
//     deadline fire in the order they were scheduled (FIFO).
//   - schedule(0, fn) is due immediately and fires on the next
//     advance() call, including advance(0).
//   - Callbacks may schedule and cancel timers, including timers
//     due in the same tick that have not fired yet. A callback
//     that keeps scheduling zero-delay timers will keep advance()
//     busy forever, exactly like a busy event loop.
//   - cancel() returns false for an unknown id, an id that
//     already fired, and a second cancel of the same id.
//   - Not thread-safe by design: it belongs to one event-loop
//     thread, like the timers in most network servers.

#pragma once

#include <cstddef>
#include <cstdint>
#include <functional>
#include <limits>
#include <list>
#include <stdexcept>
#include <unordered_map>
#include <utility>
#include <vector>

class TimerWheel {
public:
    using Callback = std::function<void()>;
    using TimerId = std::uint64_t;

    explicit TimerWheel(std::size_t wheel_size = 512)
        : buckets_(wheel_size) {
        if (wheel_size == 0) {
            throw std::invalid_argument("wheel_size must be at least 1");
        }
    }

    // Node iterators are stored in the id map, so copying or
    // moving the wheel would leave them pointing at the old lists.
    TimerWheel(const TimerWheel&) = delete;
    TimerWheel& operator=(const TimerWheel&) = delete;
    TimerWheel(TimerWheel&&) = delete;
    TimerWheel& operator=(TimerWheel&&) = delete;

    // Schedule fn to fire delay_ticks from now. Returns the id
    // used to cancel it. Ids are never reused.
    TimerId schedule(std::uint64_t delay_ticks, Callback fn) {
        if (!fn) {
            throw std::invalid_argument("callback must not be empty");
        }
        if (delay_ticks >
            std::numeric_limits<std::uint64_t>::max() - now_) {
            throw std::overflow_error("deadline overflows the tick count");
        }
        const std::uint64_t deadline = now_ + delay_ticks;
        const std::size_t bucket =
            static_cast<std::size_t>(deadline % buckets_.size());
        const TimerId id = next_id_++;
        buckets_[bucket].push_back(Entry{id, deadline, std::move(fn)});
        auto node = buckets_[bucket].end();
        --node;
        index_.emplace(id, Location{bucket, node});
        return id;
    }

    // Cancel a pending timer. True if it was pending and is now
    // removed, false if the id is unknown or already fired.
    bool cancel(TimerId id) {
        auto it = index_.find(id);
        if (it == index_.end()) {
            return false;
        }
        buckets_[it->second.bucket].erase(it->second.node);
        index_.erase(it);
        return true;
    }

    // Move time forward by ticks, firing every timer that comes
    // due, in deadline order. Returns how many timers fired.
    std::size_t advance(std::uint64_t ticks) {
        if (ticks > std::numeric_limits<std::uint64_t>::max() - now_) {
            throw std::overflow_error("tick count overflows");
        }
        const std::uint64_t target = now_ + ticks;
        std::size_t fired = 0;
        while (true) {
            fired += fire_due_in_current_bucket();
            if (now_ == target) {
                break;
            }
            if (index_.empty()) {
                // Nothing can fire; jump straight to the target
                // instead of stepping through empty ticks. New
                // timers can only appear from a callback, and no
                // callback runs while the wheel is empty.
                now_ = target;
                break;
            }
            ++now_;
        }
        return fired;
    }

    std::uint64_t now() const { return now_; }
    std::size_t pending() const { return index_.size(); }
    std::size_t wheel_size() const { return buckets_.size(); }

private:
    struct Entry {
        TimerId id;
        std::uint64_t deadline;
        Callback fn;
    };
    struct Location {
        std::size_t bucket;
        typename std::list<Entry>::iterator node;
    };

    // Fire due timers in the current tick's bucket one at a time,
    // rescanning after each callback. Firing one by one (instead
    // of extracting a batch) is what lets a callback cancel a
    // same-tick timer that has not fired yet, or schedule a
    // zero-delay timer that fires in this same advance() call.
    std::size_t fire_due_in_current_bucket() {
        std::size_t fired = 0;
        const std::size_t bucket =
            static_cast<std::size_t>(now_ % buckets_.size());
        while (true) {
            auto& entries = buckets_[bucket];
            auto due = entries.begin();
            while (due != entries.end() && due->deadline > now_) {
                ++due;
            }
            if (due == entries.end()) {
                break;
            }
            // Remove before invoking, so the callback sees the
            // timer as already fired (cancel of its own id is
            // false) and cannot invalidate the node mid-call.
            Callback fn = std::move(due->fn);
            index_.erase(due->id);
            entries.erase(due);
            ++fired;
            fn();
        }
        return fired;
    }

    std::vector<std::list<Entry>> buckets_;
    std::unordered_map<TimerId, Location> index_;
    std::uint64_t now_ = 0;
    TimerId next_id_ = 1;
};
