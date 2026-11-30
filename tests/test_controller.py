"""
Tests for controller.py. Run from the project folder with:

    python -m unittest discover -s tests -v

They need no window and nothing installed: see tests/fakes.py.
"""

import random
import unittest

from fakes import Sim, VEHICLE_TYPES, controller as C

ARRIVAL = 14.5   # the autopilot counts "within 14 units" as arrived


class ClampPointTests(unittest.TestCase):
    def test_clamp_point_moves_points_inside_the_margin(self):
        self.assertEqual(C.clamp_point(2, 2), (C.X_MIN, C.Y_MIN))
        self.assertEqual(C.clamp_point(899, 599), (C.X_MAX, C.Y_MAX))
        self.assertEqual(C.clamp_point(890, 100), (C.X_MAX, 100))
        self.assertEqual(C.clamp_point(450, 300), (450, 300))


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

    def test_random_clicks_always_arrive_and_stay_inside(self):
        random.seed(5)
        for vehicle_type in VEHICLE_TYPES:
            for trip in range(15):
                x = random.uniform(40, 860)
                y = random.uniform(40, 560)
                heading = random.uniform(-3.2, 3.2)
                target = (random.uniform(0, 900), random.uniform(0, 600))
                with self.subTest(vehicle=vehicle_type, trip=trip, start=(round(x), round(y)),
                                  target=(round(target[0]), round(target[1]))):
                    sim = Sim(vehicle_type, x, y, heading)
                    sim.click(*target)
                    self.assertTrue(sim.run_trip(120))
                    self.assertFalse(sim.left_world)
                    self.assertLessEqual(sim.distance_to(*C.clamp_point(*target)), ARRIVAL)


class ArrivalTests(unittest.TestCase):
    def test_arrival_brakes_instead_of_stopping_dead(self):
        for vehicle_type in VEHICLE_TYPES:
            with self.subTest(vehicle=vehicle_type):
                sim = Sim(vehicle_type)
                sim.click(800, 300)
                self.assertTrue(sim.run_until(lambda: sim.controller.mode == C.STOPPING, 60))
                self.assertGreater(abs(sim.vehicle.speed), C.STOP_SPEED)   # arrived still moving
                frames = 0
                while sim.controller.mode != C.IDLE:
                    sim.step()
                    frames += 1
                    self.assertLess(frames, 600)
                self.assertGreater(frames, 3)             # it took several frames, not one
                self.assertEqual(sim.vehicle.speed, 0)

    def test_arrival_clears_the_trip(self):
        sim = Sim("boat")
        sim.click(600, 300)
        self.assertTrue(sim.run_trip(60))
        self.assertIsNone(sim.display.marker)
        self.assertFalse(sim.autopilot.has_destination())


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

    def test_a_key_press_cancels_the_trip(self):
        for vehicle_type in VEHICLE_TYPES:
            with self.subTest(vehicle=vehicle_type):
                sim = Sim(vehicle_type)
                sim.click(800, 300)
                sim.run(1)
                self.assertEqual(sim.controller.mode, C.AUTOPILOT)
                sim.tap("up", 3)
                sim.run(0.5)
                self.assertEqual(sim.controller.mode, C.IDLE)
                self.assertIsNone(sim.display.marker)
                self.assertFalse(sim.autopilot.has_destination())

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


class HardWallTests(unittest.TestCase):
    def test_holding_forward_never_leaves_the_world(self):
        for vehicle_type in VEHICLE_TYPES:
            with self.subTest(vehicle=vehicle_type):
                sim = Sim(vehicle_type)
                sim.hold("up")
                sim.run(30)
                self.assertFalse(sim.left_world)
                self.assertGreater(sim.clamp_hits, 0)     # the wall is what stopped it

    def test_reversing_into_the_wall_is_held_too(self):
        for vehicle_type in VEHICLE_TYPES:
            with self.subTest(vehicle=vehicle_type):
                sim = Sim(vehicle_type)
                sim.hold("down")
                sim.run(60)
                self.assertFalse(sim.left_world)

    def test_the_wall_zeroes_the_speed(self):
        sim = Sim("car")
        sim.hold("up")
        sim.run(10)
        self.assertEqual(sim.vehicle.x, C.X_MAX)
        self.assertLess(sim.vehicle.speed, 5)

    def test_a_vehicle_can_back_away_from_the_wall(self):
        sim = Sim("car")
        sim.hold("up")
        sim.run(10)
        sim.release("up")
        sim.hold("down")
        sim.run(2)
        self.assertLess(sim.vehicle.x, C.X_MAX - 20)


if __name__ == "__main__":
    unittest.main()
