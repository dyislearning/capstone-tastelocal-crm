from datetime import date, timedelta

from django.core.management import call_command
from django.test import Client, TestCase
from django.urls import reverse

from core.models import Booking, Guest, Review, Vendor


class TasteLocalFeatureTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_data', '--reset-test-data', '--skip-translations')

    def setUp(self):
        self.client = Client()

    def test_a_discover_without_location(self):
        resp = self.client.get(reverse('discover'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Janggut Laksa')

    def test_a_discover_with_location(self):
        resp = self.client.get(reverse('discover'), {'lat': '1.3065', 'lng': '103.9028'})
        self.assertEqual(resp.status_code, 200)

    def test_a_home_with_and_without_location(self):
        self.assertEqual(self.client.get(reverse('home')).status_code, 200)
        self.assertEqual(
            self.client.get(reverse('home'), {'lat': '1.31', 'lng': '103.90'}).status_code,
            200,
        )

    def test_b_itinerary_quick_start(self):
        resp = self.client.post(reverse('itinerary_quick_start'), {'mode': 'hidden_gems'})
        self.assertEqual(resp.status_code, 302)
        self.assertIn('itinerary', self.client.session)

    def test_c_itinerary_ai(self):
        start = date.today()
        end = start + timedelta(days=2)
        resp = self.client.post(reverse('itinerary_ai'), {
            'pax': 2,
            'start_date': start.isoformat(),
            'end_date': end.isoformat(),
            'cuisine': '',
            'dietary': [],
        })
        self.assertEqual(resp.status_code, 302)
        self.assertIn('itinerary', self.client.session)

    def test_c3_itinerary_ai_unique_vendors_and_mix(self):
        start = date.today()
        end = start + timedelta(days=2)
        self.client.post(reverse('itinerary_ai'), {
            'pax': 2,
            'start_date': start.isoformat(),
            'end_date': end.isoformat(),
            'cuisine': '',
            'dietary': [],
        })
        itinerary = self.client.session['itinerary']
        vendor_ids = []
        for day in itinerary['days']:
            lunch_vendor = None
            for slot in day['slots']:
                vendor_ids.append(slot['vendor_id'])
                if slot['slot'] == 'lunch':
                    lunch_vendor = Vendor.objects.get(id=slot['vendor_id'])
            self.assertIsNotNone(lunch_vendor)
            self.assertTrue(lunch_vendor.is_popular)
        self.assertEqual(len(vendor_ids), len(set(vendor_ids)))
        self.assertTrue(
            any(Vendor.objects.get(id=vid).is_hidden_gem for vid in vendor_ids),
        )

    def test_c4_itinerary_ai_rejects_more_than_four_days(self):
        start = date.today()
        end = start + timedelta(days=4)
        resp = self.client.post(reverse('itinerary_ai'), {
            'pax': 2,
            'start_date': start.isoformat(),
            'end_date': end.isoformat(),
            'cuisine': '',
            'dietary': [],
        })
        self.assertEqual(resp.status_code, 200)
        self.assertNotIn('itinerary', self.client.session)
        self.assertContains(resp, 'limited to 4 days')

    def test_d3_booking_rejects_past_date(self):
        vendor = Vendor.objects.get(slug='seng-house')
        resp = self.client.post(reverse('book_vendor', kwargs={'slug': vendor.slug}), {
            'display_name': 'Past Date Booker',
            'email': 'past.date@example.com',
            'country': 'Singapore',
            'your_language': 'English',
            'pax': 2,
            'booking_date': (date.today() - timedelta(days=1)).isoformat(),
            'booking_time': '12:00',
            'special_request': '',
        })
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(Booking.objects.filter(guest__email='past.date@example.com').exists())

    def test_d_booking_traveller_view(self):
        vendor = Vendor.objects.get(slug='seng-house')
        resp = self.client.post(reverse('book_vendor', kwargs={'slug': vendor.slug}), {
            'display_name': 'Test Traveller',
            'email': 'test.traveller@example.com',
            'country': 'Singapore',
            'your_language': 'English',
            'pax': 2,
            'booking_date': (date.today() + timedelta(days=4)).isoformat(),
            'booking_time': '12:00',
            'special_request': 'High chair needed',
        })
        self.assertEqual(resp.status_code, 302)
        booking = Booking.objects.filter(guest__email='test.traveller@example.com').latest('id')
        self.assertEqual(booking.status, Booking.STATUS_PENDING)

    def test_d2_new_booking_guest_request_translated(self):
        """New bookings must persist Groq translation at creation time."""
        from core.utils import _get_groq_api_key

        if not _get_groq_api_key():
            self.skipTest('No Groq API key configured in .env')

        vendor = Vendor.objects.get(slug='awfully-chocolate')
        resp = self.client.post(reverse('book_vendor', kwargs={'slug': vendor.slug}), {
            'display_name': 'Translation Test',
            'email': 'translation.test@example.com',
            'country': 'Malaysia',
            'your_language': 'Malay',
            'pax': 2,
            'booking_date': (date.today() + timedelta(days=5)).isoformat(),
            'booking_time': '18:30',
            'special_request': 'Boleh tak tempah meja dekat tingkap?',
        })
        self.assertEqual(resp.status_code, 302)
        booking = Booking.objects.filter(guest__email='translation.test@example.com').latest('id')
        self.assertTrue(booking.translated_request.strip(), 'translated_request should not be empty')
        self.assertNotEqual(booking.translated_request.strip(), booking.special_request.strip())

    def test_e_vendor_booking_response(self):
        vendor = Vendor.objects.get(slug='janggut-laksa')
        booking = Booking.objects.filter(vendor=vendor, status=Booking.STATUS_PENDING).first()
        self.assertIsNotNone(booking)
        self.client.login(username='janggut-laksa', password='vendor123')
        resp = self.client.post(
            reverse('vendor_booking_action', kwargs={'booking_id': booking.id}),
            {'action': 'accept', 'vendor_note': 'See you soon!'},
        )
        self.assertEqual(resp.status_code, 302)
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.STATUS_ACCEPTED)
        self.assertIsNotNone(booking.review_token)

    def test_f_review_from_booking_complete_link(self):
        booking = Booking.objects.filter(
            status=Booking.STATUS_ACCEPTED,
            review_token__isnull=False,
            guest__email='sarah.chen@example.com',
            vendor__slug='creamier-east-coast',
        ).first()
        self.assertIsNotNone(booking)
        Review.objects.filter(vendor=booking.vendor, guest=booking.guest).delete()
        booking.vendor.recalculate_rating()

        resp = self.client.get(reverse('booking_status', kwargs={'token': booking.cancel_token}))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'review')

        resp = self.client.post(reverse('leave_review', kwargs={'token': booking.review_token}), {
            'rating': '5',
            'comment': 'Amazing ice cream experience!',
        })
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(Review.objects.filter(guest=booking.guest, vendor=booking.vendor).exists())

    def test_g_vendor_does_not_see_guest_email_on_reviews(self):
        self.client.login(username='janggut-laksa', password='vendor123')
        resp = self.client.get(reverse('vendor_dashboard') + '?tab=reviews')
        self.assertEqual(resp.status_code, 200)
        guest = Guest.objects.get(email='emma.wilson@example.co.uk')
        self.assertNotContains(resp, guest.email)
        self.assertContains(resp, guest.display_name)

    def test_c2_itinerary_ai_insufficient_vendors(self):
        start = date.today()
        end = start + timedelta(days=2)
        resp = self.client.post(reverse('itinerary_ai'), {
            'pax': 2,
            'start_date': start.isoformat(),
            'end_date': end.isoformat(),
            'cuisine': 'Peranakan',
            'dietary': [],
        })
        self.assertEqual(resp.status_code, 200)
        self.assertNotIn('itinerary', self.client.session)
        self.assertContains(resp, 'Not enough matching vendors')

    def test_h_vendor_rating_recalculated(self):
        vendor = Vendor.objects.get(slug='janggut-laksa')
        before_count = vendor.review_count
        guest = Guest.objects.get(email='tanaka.yuki@example.jp')
        Review.objects.create(
            vendor=vendor,
            guest=guest,
            author_name=guest.display_name,
            country=guest.country,
            rating=3,
            comment='Decent but crowded.',
        )
        vendor.refresh_from_db()
        self.assertGreater(vendor.review_count, before_count)