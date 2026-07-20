from django.test import SimpleTestCase

from datetime import date, timedelta

from core.utils import (
    _assign_ai_itinerary_days,
    haversine_km,
    is_failed_translation,
    _prompt_language,
    vendor_matches_dietary,
)


class HaversineTests(SimpleTestCase):
    """Unit tests for distance calculation function."""

    def test_haversine_same_point(self):
        """Distance between the same point should be zero."""
        dist = haversine_km(1.3065, 103.9028, 1.3065, 103.9028)
        self.assertAlmostEqual(dist, 0.0, places=2)

    def test_haversine_known_distance(self):
        """Roughly 1.1 km between two nearby points in Katong area."""
        dist = haversine_km(1.3065, 103.9028, 1.3165, 103.9028)
        self.assertGreater(dist, 1.0)
        self.assertLess(dist, 1.3)

    def test_haversine_returns_float(self):
        dist = haversine_km(1.3, 103.9, 1.31, 103.91)
        self.assertIsInstance(dist, float)


class IsFailedTranslationTests(SimpleTestCase):
    """Unit tests for translation failure detection logic."""

    def test_returns_false_when_source_empty(self):
        self.assertFalse(is_failed_translation('', 'Hello'))
        self.assertFalse(is_failed_translation(None, 'Hello'))

    def test_returns_true_when_translated_empty(self):
        self.assertTrue(is_failed_translation('Allergic to nuts', ''))
        self.assertTrue(is_failed_translation('Allergic to nuts', None))

    def test_returns_true_when_ai_fallback(self):
        self.assertTrue(is_failed_translation('Hello', '[AI translation unavailable]'))

    def test_returns_true_when_translated_equals_source(self):
        self.assertTrue(is_failed_translation('Hello there', 'Hello there'))

    def test_returns_false_for_good_translation(self):
        self.assertFalse(is_failed_translation('I am allergic to seafood', '我对海鲜过敏'))


class PromptLanguageTests(SimpleTestCase):
    """Unit tests for language prompt name helper."""

    def test_known_languages(self):
        self.assertEqual(_prompt_language('Chinese'), 'Simplified Chinese')
        self.assertEqual(_prompt_language('English'), 'English')
        self.assertEqual(_prompt_language('Japanese'), 'Japanese')

    def test_unknown_language_returns_original(self):
        self.assertEqual(_prompt_language('Klingon'), 'Klingon')
        self.assertEqual(_prompt_language(''), '')


class VendorMatchesDietaryTests(SimpleTestCase):
    """Unit tests for dietary matching logic using a simple mock object."""

    class MockVendor:
        def __init__(self, tags):
            self._tags = tags

        def get_dietary_tags_list(self):
            return self._tags

    def test_no_requirements_always_matches(self):
        vendor = self.MockVendor(['halal', 'vegetarian'])
        self.assertTrue(vendor_matches_dietary(vendor, []))
        self.assertTrue(vendor_matches_dietary(vendor, None))

    def test_matches_when_all_requirements_present(self):
        vendor = self.MockVendor(['halal', 'vegetarian', 'gluten-free'])
        self.assertTrue(vendor_matches_dietary(vendor, ['halal', 'vegetarian']))

    def test_fails_when_requirement_missing(self):
        vendor = self.MockVendor(['halal'])
        self.assertFalse(vendor_matches_dietary(vendor, ['halal', 'vegan']))

    def test_case_insensitive_matching(self):
        vendor = self.MockVendor(['Halal', 'Vegetarian'])
        self.assertTrue(vendor_matches_dietary(vendor, ['halal', 'vegetarian']))


class AssignAiItineraryTests(SimpleTestCase):
    class MockVendor:
        _id_counter = 1

        def __init__(self, is_hidden_gem=False, is_popular=False, name='Vendor'):
            self.id = AssignAiItineraryTests.MockVendor._id_counter
            AssignAiItineraryTests.MockVendor._id_counter += 1
            self.slug = f'vendor-{self.id}'
            self.name = name
            self.cuisine = 'Chinese'
            self.area = 'Katong'
            self.display_image = '/static/test.jpg'
            self.rating = 4.5
            self.description = 'Test vendor description.'
            self.opening_hours = '10:00–20:00'
            self.is_hidden_gem = is_hidden_gem
            self.is_popular = is_popular

    def setUp(self):
        self.MockVendor._id_counter = 1

    def test_assigns_unique_vendors_with_hidden_gem_and_daily_popular(self):
        pool = []
        for i in range(6):
            pool.append(self.MockVendor(is_popular=True))
        for i in range(3):
            pool.append(self.MockVendor(is_hidden_gem=True))

        start = date.today()
        end = start + timedelta(days=2)
        days, fail = _assign_ai_itinerary_days(pool, start, end, pax=2)
        self.assertIsNone(fail)
        vendor_ids = [slot['vendor_id'] for day in days for slot in day['slots']]
        self.assertEqual(len(vendor_ids), len(set(vendor_ids)))
        self.assertEqual(len(days), 3)
        self.assertTrue(any(
            next(v for v in pool if v.id == vid).is_hidden_gem for vid in vendor_ids
        ))
        for day in days:
            lunch = next(slot for slot in day['slots'] if slot['slot'] == 'lunch')
            vendor = next(v for v in pool if v.id == lunch['vendor_id'])
            self.assertTrue(vendor.is_popular)

    def test_fails_when_not_enough_popular_vendors(self):
        pool = [self.MockVendor(is_hidden_gem=True, is_popular=True) for _ in range(3)]
        pool += [self.MockVendor(is_hidden_gem=True) for _ in range(9)]
        start = date.today()
        end = start + timedelta(days=3)
        days, fail = _assign_ai_itinerary_days(pool, start, end, pax=2)
        self.assertIsNone(days)
        self.assertIsNotNone(fail)


if __name__ == '__main__':
    # Allows running this file directly for quick checks
    import django
    from django.conf import settings
    if not settings.configured:
        settings.configure(
            INSTALLED_APPS=['django.contrib.contenttypes'],
            USE_TZ=True,
            SECRET_KEY='dummy-for-unit-tests',
            DEFAULT_LAT=1.3065,
            DEFAULT_LNG=103.9028,
        )
    django.setup()
    from django.test.utils import get_runner
    TestRunner = get_runner(settings)
    test_runner = TestRunner(verbosity=2, interactive=False, keepdb=False)
    failures = test_runner.run_tests(['core.tests.test_unit_utils'])