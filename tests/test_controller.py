"""
Tests for controller.py. Run from the project folder with:

    python -m unittest discover -s tests -v

They need no window and nothing installed: see tests/fakes.py.
"""

import math
import random
import unittest

from fakes import Sim, VEHICLE_TYPES, controller as C

ARRIVAL = 14.5   # the autopilot counts "within 14 units" as arrived


class PureFunctionTests(unittest.TestCase):
    def test_clamp_point_moves_points_inside_the_margin(self):
        self.assertEqual(C.clamp_point(2, 2), (C.X_MIN, C.Y_MIN))
        self.assertEqual(C.clamp_point(899, 599), (C.X_MAX, C.Y_MAX))
        self.assertEqual(C.clamp_point(450, 300), (450, 300))

    def test_distance_to_wall(self):
        self.assertAlmostEqual(C.distance_to_wall(100, 300, 1, 0), C.X_MAX - 100)
        self.assertAlmostEqual(C.distance_to_wall(100, 300, -1, 0), 100 - C.X_MIN)
        self.assertAlmostEqual(C.distance_to_wall(450, 100, 0, -1), 100 - C.Y_MIN)
        self.assertEqual(C.distance_to_wall(C.X_MAX, 300, 1, 0), 0.0)

    def test_wall_safety_leaves_open_water_alone(self):
        throttle, braking = C.limit_for_walls(1.0, 450, 300, 0.0, 100)
        self.assertEqual(throttle, 1.0)
        self.assertFalse(braking)

    def test_wall_safety_brakes_when_too_fast_for_the_wall(self):
        # 20 units from the wall at 100 units/s: cannot possibly stop in time.
        throttle, braking = C.limit_for_walls(1.0, C.X_MAX - 20, 300, 0.0, 100)
        self.assertLess(throttle, 0)
        self.assertTrue(braking)

    def test_wall_safety_allows_reversing_away_from_a_wall(self):
        throttle, _ = C.limit_for_walls(-1.0, C.X_MAX, 300, 0.0, 0.0)
        self.assertEqual(throttle, -1.0)

    def test_wall_safety_blocks_driving_into_a_wall_from_rest(self):
        throttle, _ = C.limit_for_walls(1.0, C.X_MAX, 300, 0.0, 0.0)
        self.assertLessEqual(throttle, 0.0)


class ClickTests(unittest.TestCase):
    def test_click_drives_to_the_point_and_stops(self):
        targets = [(800, 300), (100, 100), (450, 520), (40, 40), (870, 570), (100, 300)]
        for vehicle_type in VEHICLE_TYPES:
            for target in targets:
                with self.subTest(vehicle=vehicle_type, target=target):
                    sim = Sim(vehicle_type)
                    sim.click(*target)
                    self.assertTrue(sim.run_trip(60))
                    self.assertLessEqual(sim.distance_to(*target), ARRIVAL)
                    self.assertEqual(sim.vehicle.speed, 0)
                    self.assertIsNone(sim.display.marker)
                    self.assertFalse(sim.autopilot.has_destination())

    def test_marker_shows_while_travelling(self):
        sim = Sim("boat")
        sim.click(800, 300)
        sim.run(1.0)
        self.assertEqual(sim.display.marker, (800, 300))
        self.assertEqual(sim.controller.mode, C.AUTOPILOT)

    def test_click_in_the_margin_is_moved_inside(self):
        sim = Sim("car")
        sim.click(2, 2)
        self.assertEqual(sim.display.marker, (C.X_MIN, C.Y_MIN))
        self.assertTrue(sim.run_trip(60))
        self.assertLessEqual(sim.distance_to(C.X_MIN, C.Y_MIN), ARRIVAL)

    def test_the_picture_always_matches_the_vehicle(self):
        sim = Sim("boat")
        sim.click(700, 150)
        for _ in range(300):
            sim.step()
            v = sim.vehicle
            self.assertEqual(sim.display.pose, (v.x, v.y, v.heading))


class ManualTests(unittest.TestCase):
    def test_up_drives_forward_and_down_reverses(self):
        sim = Sim("boat")
        sim.hold("up")
        sim.run(2)
        self.assertGreater(sim.vehicle.speed, 0)
        self.assertEqual(sim.controller.mode, C.MANUAL)

        sim = Sim("boat")
        sim.hold("s")
        sim.run(3)
        self.assertLess(sim.vehicle.speed, 0)

    def test_left_and_right_steer(self):
        sim = Sim("car")
        sim.hold("up", "right")
        sim.run(1)
        self.assertGreater(sim.vehicle.heading, 0)       # y grows downward, so right is positive
        sim = Sim("car")
        sim.hold("up", "left")
        sim.run(1)
        self.assertLess(sim.vehicle.heading, 0)

    def test_releasing_the_keys_returns_to_idle(self):
        sim = Sim("car")
        sim.tap("up", 10)
        sim.run(0.1)
        self.assertEqual(sim.controller.mode, C.IDLE)

    def test_clicks_are_ignored_while_a_key_is_held(self):
        sim = Sim("car")
        sim.hold("up")
        sim.run(0.5)
        sim.click(100, 100)
        self.assertIsNone(sim.display.marker)
        self.assertEqual(sim.controller.mode, C.MANUAL)
        sim.release("up")
        sim.run(0.2)
        self.assertEqual(sim.controller.mode, C.IDLE)     # the click did not start a trip later

    def test_click_just_after_releasing_a_key_works(self):
        sim = Sim("car")
        sim.hold("up")
        sim.run(0.5)
        sim.release("up")
        sim.click(100, 100)
        sim.step()
        self.assertEqual(sim.controller.mode, C.AUTOPILOT)


class PauseAndResumeTests(unittest.TestCase):
    def start_trip_then_tap_a_key(self, vehicle_type="boat"):
        sim = Sim(vehicle_type)
        sim.click(800, 300)
        sim.run(2.0)
        sim.tap("left", 10)
        return sim

    def test_a_key_press_pauses_the_trip_and_keeps_it(self):
        sim = self.start_trip_then_tap_a_key()
        self.assertEqual(sim.controller.mode, C.PAUSED)
        self.assertEqual(len(sim.controller.queue), 1)
        self.assertEqual(sim.display.marker, (800, 300))

    def test_paused_vehicle_stays_put(self):
        sim = self.start_trip_then_tap_a_key()
        sim.run(10)
        where = (sim.vehicle.x, sim.vehicle.y)
        sim.run(5)
        self.assertEqual(sim.controller.mode, C.PAUSED)
        self.assertEqual(sim.vehicle.speed, 0)
        self.assertEqual((sim.vehicle.x, sim.vehicle.y), where)

    def test_r_resumes_and_the_trip_finishes(self):
        sim = self.start_trip_then_tap_a_key()
        sim.run(10)
        sim.press_once("r")
        self.assertEqual(sim.controller.mode, C.AUTOPILOT)
        self.assertTrue(sim.run_trip(60))
        self.assertLessEqual(sim.distance_to(800, 300), ARRIVAL)

    def test_r_does_nothing_when_there_is_no_trip(self):
        sim = Sim("car")
        sim.hold("r")
        sim.run(0.5)
        self.assertEqual(sim.controller.mode, C.IDLE)

    def test_esc_cancels_a_trip_in_progress_and_brakes(self):
        sim = Sim("boat")
        sim.click(800, 300)
        sim.run(2.5)
        sim.press_once("escape")
        self.assertEqual(sim.controller.mode, C.STOPPING)
        self.assertIsNone(sim.display.marker)
        self.assertFalse(sim.autopilot.has_destination())
        self.assertTrue(sim.run_trip(20))
        self.assertEqual(sim.vehicle.speed, 0)

    def test_esc_cancels_a_paused_trip(self):
        sim = self.start_trip_then_tap_a_key("drone")
        sim.press_once("escape")
        self.assertEqual(sim.controller.mode, C.IDLE)
        self.assertIsNone(sim.display.marker)

    def test_a_new_click_replaces_a_paused_trip(self):
        sim = self.start_trip_then_tap_a_key()
        sim.click(300, 450)
        self.assertEqual(sim.controller.mode, C.AUTOPILOT)
        self.assertEqual(list(sim.controller.queue), [(300, 450)])


class QueueTests(unittest.TestCase):
    def test_waypoints_are_visited_in_order(self):
        sim = Sim("drone")
        points = [(200, 200), (700, 150), (650, 500)]
        sim.click(*points[0])
        sim.click(*points[1], shift=True)
        sim.click(*points[2], shift=True)
        self.assertEqual(len(sim.controller.queue), 3)

        markers = [sim.display.marker]
        for _ in range(60 * 60):
            sim.step()
            if sim.display.marker != markers[-1]:
                markers.append(sim.display.marker)
            if sim.controller.mode == C.IDLE:
                break
        self.assertEqual(markers, points + [None])
        self.assertLessEqual(sim.distance_to(*points[-1]), ARRIVAL)

    def test_shift_click_with_no_trip_starts_one(self):
        sim = Sim("car")
        sim.click(300, 300, shift=True)
        self.assertEqual(sim.controller.mode, C.AUTOPILOT)
        self.assertEqual(len(sim.controller.queue), 1)

    def test_plain_click_replaces_the_queue(self):
        sim = Sim("car")
        sim.click(300, 300)
        sim.click(500, 100, shift=True)
        sim.click(700, 100)
        self.assertEqual(list(sim.controller.queue), [(700, 100)])

    def test_shift_click_while_paused_adds_but_stays_paused(self):
        sim = Sim("car")
        sim.click(300, 300)
        sim.run(0.5)
        sim.tap("up", 3)
        sim.click(600, 100, shift=True)
        self.assertEqual(sim.controller.mode, C.PAUSED)
        self.assertEqual(len(sim.controller.queue), 2)


class WallTests(unittest.TestCase):
    def test_holding_forward_never_touches_the_hard_wall(self):
        for vehicle_type in VEHICLE_TYPES:
            with self.subTest(vehicle=vehicle_type):
                sim = Sim(vehicle_type)
                sim.hold("up")
                braked = False
                for _ in range(60 * 30):
                    sim.step()
                    braked = braked or sim.controller.auto_braking
                self.assertTrue(braked)
                self.assertFalse(sim.left_world)
                self.assertEqual(sim.clamp_hits, 0)

    def test_a_coasting_boat_is_stopped_before_the_wall(self):
        sim = Sim("boat", x=100)
        sim.hold("up")
        sim.run(3)
        self.assertGreater(sim.vehicle.speed, 100)        # really was at speed
        sim.release("up")
        sim.run(15)
        self.assertEqual(sim.vehicle.speed, 0)
        self.assertEqual(sim.clamp_hits, 0)
        self.assertFalse(sim.left_world)

    def test_the_hard_wall_holds_even_without_the_safety_layer(self):
        original = C.limit_for_walls
        C.limit_for_walls = lambda throttle, x, y, heading, speed: (throttle, False)
        try:
            for vehicle_type in VEHICLE_TYPES:
                with self.subTest(vehicle=vehicle_type):
                    sim = Sim(vehicle_type)
                    sim.hold("up")
                    sim.run(30)
                    self.assertFalse(sim.left_world)
                    self.assertGreater(sim.clamp_hits, 0)
        finally:
            C.limit_for_walls = original

    def test_autopilot_backs_off_a_wall_it_is_stopped_facing(self):
        for vehicle_type in VEHICLE_TYPES:
            with self.subTest(vehicle=vehicle_type):
                sim = Sim(vehicle_type)
                sim.hold("up")
                sim.run(40)                               # drive into the right wall and stop
                sim.release("up")
                sim.run(2)
                sim.click(300, 450)
                backed_off = False
                for _ in range(60 * 60):
                    sim.step()
                    backed_off = backed_off or sim.controller.backing_out
                    if sim.controller.mode == C.IDLE:
                        break
                self.assertTrue(backed_off)
                self.assertLessEqual(sim.distance_to(300, 450), ARRIVAL)
                self.assertFalse(sim.left_world)

    def test_status_says_how_to_back_away_when_the_wall_blocks_the_driver(self):
        # On the top edge, pointing slightly into the wall: stopped, and it cannot turn.
        sim = Sim("submarine", 100, C.Y_MIN, -0.05)
        sim.hold("up")
        sim.run(2)
        self.assertEqual(sim.vehicle.speed, 0)
        self.assertIn("back away", sim.display.status)

        sim.release("up")
        sim.hold("down")                                  # backing away works...
        sim.run(1)
        self.assertLess(sim.vehicle.speed, 0)
        self.assertNotIn("back away", sim.display.status)  # ...and the hint goes

    def test_no_wall_hint_in_open_water(self):
        sim = Sim("submarine")
        sim.hold("up")
        sim.run(2)
        self.assertNotIn("back away", sim.display.status)

    def test_corner_to_opposite_corner(self):
        for vehicle_type in ("car", "boat", "submarine"):
            with self.subTest(vehicle=vehicle_type):
                sim = Sim(vehicle_type, x=860, y=560, heading=math.pi / 4)
                sim.click(40, 40)
                self.assertTrue(sim.run_trip(90))
                self.assertFalse(sim.left_world)

    def test_a_vehicle_stuck_in_a_corner_gives_up_and_says_so(self):
        # Found by the random trips below: a submarine ends up in the bottom-right
        # corner with walls close in front and behind, and cannot turn at zero speed.
        sim = Sim("submarine", 103.95, 558.85, -1.3055)
        sim.click(887.74, 581.49)
        sim.click(196.31, 223.18, shift=True)
        self.assertTrue(sim.run_trip(60))
        self.assertIn("Stuck", sim.controller.notice)
        self.assertFalse(sim.autopilot.has_destination())
        self.assertIsNone(sim.display.marker)
        self.assertIn("Stuck", sim.display.status)


class RandomTests(unittest.TestCase):
    """Many seeded random trips: the vehicle should always get there and stay in the world."""

    TRIPS_PER_VEHICLE = 25

    def test_random_trips_arrive_and_stay_inside(self):
        random.seed(11)
        for vehicle_type in VEHICLE_TYPES:
            for trip in range(self.TRIPS_PER_VEHICLE):
                x = random.uniform(40, 860)
                y = random.uniform(40, 560)
                heading = random.uniform(-3.2, 3.2)
                points = [(random.uniform(0, 900), random.uniform(0, 600))
                          for _ in range(random.choice([1, 1, 2, 3]))]
                label = "%s trip %d start (%d, %d) points %s" % (
                    vehicle_type, trip, x, y, [(round(a), round(b)) for a, b in points])
                with self.subTest(label):
                    sim = Sim(vehicle_type, x, y, heading)
                    sim.click(*points[0])
                    for point in points[1:]:
                        sim.click(*point, shift=True)
                    self.assertTrue(sim.run_trip(150))
                    self.assertFalse(sim.left_world)
                    last = C.clamp_point(*points[-1])
                    self.assertLessEqual(sim.distance_to(*last), ARRIVAL)

    def test_random_key_mashing_never_leaves_the_world(self):
        random.seed(3)
        names = ["up", "down", "left", "right", "w", "a", "r", "escape"]
        for vehicle_type in VEHICLE_TYPES:
            with self.subTest(vehicle=vehicle_type):
                sim = Sim(vehicle_type)
                for frame in range(60 * 60):
                    if frame % 20 == 0:
                        sim.display.keys.held = set(random.sample(names, random.randint(0, 3)))
                        if random.random() < 0.15:
                            sim.click(random.uniform(0, 900), random.uniform(0, 600),
                                      shift=random.random() < 0.5)
                    sim.step()
                self.assertFalse(sim.left_world)


if __name__ == "__main__":
    unittest.main()
