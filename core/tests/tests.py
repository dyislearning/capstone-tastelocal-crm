"""
TasteLocal core module integration tests — sections 1–6 of the test plan.

"""
from datetime import date, timedelta
from decimal import Decimal

from django.core.management import call_command
from django.test import Client, TestCase
from django.urls import reverse

from core.models import Booking, Guest, Review, Vendor
from core.utils import _get_groq_api_key


class TasteLocalCoreTests(TestCase):
    """Automated integration tests for TasteLocal MVP core modules."""

    @classmethod
    def setUpTestData(cls):
        call_command('seed_data', '--reset-test-data', '--skip-translations')

    def setUp(self):
        self.client = Client()

    # ------------------------------------------------------------------
    # 1. Search & Discovery (Nearby)
    # ------------------------------------------------------------------

    def test_it001_discover_without_location(self):
        """Discover page loads with default East Singapore vendors when no geolocation."""
        resp = self.client.get(reverse('discover'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Janggut Laksa')
        self.assertNotContains(resp, 'tl-vendor-distance')

    def test_it002_discover_with_location(self):
        """Discover page accepts lat/lng and returns vendors sorted by proximity."""
        resp = self.client.get(reverse('discover'), {'lat': '1.3065', 'lng': '103.9028'})
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'tl-vendor-distance')
        self.assertContains(resp, 'Sorted by distance from your location')

    def test_it003_home_without_location(self):
        """Homepage shows default-area nearby vendors when location is disabled."""
        resp = self.client.get(reverse('home'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Katong')
        self.assertNotContains(resp, 'km away')

    def test_it004_home_with_location(self):
        """Homepage uses supplied coordinates for nearby vendor recommendations."""
        resp = self.client.get(reverse('home'), {'lat': '1.31', 'lng': '103.90'})
        self.assertEqual(resp.status_code, 200)
        self.assertNotContains(resp, 'Showing favourites near')
        self.assertContains(resp, 'km away')

    def test_it004b_discover_persists_session_location(self):
        """Discover uses coordinates stored in session after homepage location share."""
        session = self.client.session
        session['user_lat'] = 1.31
        session['user_lng'] = 103.90
        session['using_geolocation'] = True
        session.save()
        resp = self.client.get(reverse('discover'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'tl-vendor-distance')
        self.assertContains(resp, 'Sorted by distance from your location')

    def test_it004c_vendor_detail_reserve_now_label(self):
        """Vendor detail CTA uses Reserve Now wording."""
        vendor = Vendor.objects.get(slug='janggut-laksa')
        resp = self.client.get(reverse('vendor_detail', kwargs={'slug': vendor.slug}))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Reserve Now')

    # ------------------------------------------------------------------
    # 2. Itinerary Planning
    # ------------------------------------------------------------------

    def test_it005_quick_start_hidden_gems(self):
        resp = self.client.post(reverse('itinerary_quick_start'), {'mode': 'hidden_gems'})
        self.assertEqual(resp.status_code, 302)
        self.assertIn('itinerary', self.client.session)

    def test_it006_quick_start_favourites(self):
        resp = self.client.post(reverse('itinerary_quick_start'), {'mode': 'favourites'})
        self.assertEqual(resp.status_code, 302)
        self.assertIn('itinerary', self.client.session)

    def test_it007_quick_start_surprise(self):
        resp = self.client.post(reverse('itinerary_quick_start'), {'mode': 'surprise'})
        self.assertEqual(resp.status_code, 302)
        self.assertIn('itinerary', self.client.session)

    def test_it008_plan_with_ai(self):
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

    def test_it008c_plan_with_ai_max_four_days(self):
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

    # ------------------------------------------------------------------
    # 3. Booking Management
    # ------------------------------------------------------------------

    def test_it009_booking_without_special_request(self):
        """Booking without special request succeeds without AI translation."""
        vendor = Vendor.objects.get(slug='seng-house')
        resp = self.client.post(reverse('book_vendor', kwargs={'slug': vendor.slug}), {
            'display_name': 'Plain Booker',
            'email': 'plain.booker@example.com',
            'country': 'Singapore',
            'your_language': 'English',
            'pax': 2,
            'booking_date': (date.today() + timedelta(days=3)).isoformat(),
            'booking_time': '12:00',
            'special_request': '',
        })
        self.assertEqual(resp.status_code, 302)
        booking = Booking.objects.filter(guest__email='plain.booker@example.com').latest('id')
        self.assertEqual(booking.status, Booking.STATUS_PENDING)
        self.assertEqual(booking.translated_request, '')

    def test_it010_booking_with_ai_translation(self):
        """Booking with special request persists Groq translation for the vendor."""
        if not _get_groq_api_key():
            self.skipTest('No Groq API key configured in .env')

        vendor = Vendor.objects.get(slug='awfully-chocolate')
        resp = self.client.post(reverse('book_vendor', kwargs={'slug': vendor.slug}), {
            'display_name': 'AI Booker',
            'email': 'ai.booker@example.com',
            'country': 'Malaysia',
            'your_language': 'Malay',
            'pax': 2,
            'booking_date': (date.today() + timedelta(days=6)).isoformat(),
            'booking_time': '18:30',
            'special_request': 'Boleh tak tempah meja dekat tingkap?',
        })
        self.assertEqual(resp.status_code, 302)
        booking = Booking.objects.filter(guest__email='ai.booker@example.com').latest('id')
        self.assertTrue(booking.translated_request.strip())
        self.assertNotEqual(booking.translated_request.strip(), booking.special_request.strip())

    def test_it011_cancel_booking_via_secure_link(self):
        vendor = Vendor.objects.get(slug='seng-house')
        guest = Guest.objects.create(
            email='cancel.test@example.com',
            display_name='Cancel Test',
            country='Singapore',
        )
        booking = Booking.objects.create(
            vendor=vendor,
            guest=guest,
            pax=2,
            booking_date=date.today() + timedelta(days=2),
            booking_time='12:00',
            status=Booking.STATUS_PENDING,
        )
        url = reverse('cancel_booking', kwargs={'token': booking.cancel_token})
        resp = self.client.post(url)
        self.assertEqual(resp.status_code, 200)
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.STATUS_CANCELLED)

    # ------------------------------------------------------------------
    # 4. Review Management
    # ------------------------------------------------------------------

    def test_it012_review_link_on_accepted_booking_status(self):
        booking = Booking.objects.filter(
            status=Booking.STATUS_ACCEPTED,
            review_token__isnull=False,
            guest__email='sarah.chen@example.com',
            vendor__slug='creamier-east-coast',
        ).first()
        self.assertIsNotNone(booking)
        resp = self.client.get(reverse('booking_status', kwargs={'token': booking.cancel_token}))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'review')

    def test_it013_submit_review_updates_vendor_aggregate(self):
        booking = Booking.objects.filter(
            status=Booking.STATUS_ACCEPTED,
            review_token__isnull=False,
            guest__email='sarah.chen@example.com',
            vendor__slug='creamier-east-coast',
        ).first()
        self.assertIsNotNone(booking)
        Review.objects.filter(vendor=booking.vendor, guest=booking.guest).delete()
        booking.vendor.recalculate_rating()
        before_count = booking.vendor.review_count

        resp = self.client.post(reverse('leave_review', kwargs={'token': booking.review_token}), {
            'rating': '5',
            'comment': 'Outstanding handcrafted ice cream!',
        })
        self.assertEqual(resp.status_code, 200)
        booking.vendor.refresh_from_db()
        self.assertGreater(booking.vendor.review_count, before_count)
        self.assertGreaterEqual(float(booking.vendor.rating), 4.0)

    def test_it014_google_reviews_fallback_when_no_reviews(self):
        vendor = Vendor.objects.get(slug='cheeky-bee-hoon')
        Review.objects.filter(vendor=vendor).delete()
        vendor.recalculate_rating()
        vendor.refresh_from_db()
        self.assertEqual(vendor.review_count, 0)

        resp = self.client.get(reverse('vendor_detail', kwargs={'slug': vendor.slug}))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'View on Google Reviews')
        self.assertContains(resp, 'No reviews yet')

    def test_it015_no_google_fallback_when_reviews_exist(self):
        vendor = Vendor.objects.get(slug='janggut-laksa')
        self.assertGreater(vendor.review_count, 0)
        resp = self.client.get(reverse('vendor_detail', kwargs={'slug': vendor.slug}))
        self.assertEqual(resp.status_code, 200)
        self.assertNotContains(resp, 'View on Google Reviews')

    def test_it016_reviews_on_vendor_dashboard(self):
        self.client.login(username='janggut-laksa', password='vendor123')
        resp = self.client.get(reverse('vendor_dashboard') + '?tab=reviews')
        self.assertEqual(resp.status_code, 200)
        guest = Guest.objects.get(email='emma.wilson@example.co.uk')
        self.assertNotContains(resp, guest.email)
        self.assertContains(resp, guest.display_name)

    def test_it008b_plan_with_ai_insufficient_vendors(self):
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

    # ------------------------------------------------------------------
    # 5. Vendor Dashboard
    # ------------------------------------------------------------------

    def test_it017_vendor_login(self):
        resp = self.client.post(reverse('vendor_login'), {
            'username': 'janggut-laksa',
            'password': 'vendor123',
        })
        self.assertEqual(resp.status_code, 302)
        self.assertIn('/vendor-portal/dashboard/', resp.url)

    def test_it018_vendor_edit_profile(self):
        self.client.login(username='janggut-laksa', password='vendor123')
        vendor = Vendor.objects.get(slug='janggut-laksa')
        resp = self.client.post(reverse('vendor_profile_update'), {
            'name': vendor.name,
            'tagline': 'Updated tagline for testing',
            'description': vendor.description,
            'address': vendor.address,
            'opening_hours': vendor.opening_hours,
            'preferred_language': vendor.preferred_language,
        })
        self.assertEqual(resp.status_code, 302)
        vendor.refresh_from_db()
        self.assertEqual(vendor.tagline, 'Updated tagline for testing')

    def test_it019_vendor_accept_booking_with_reply(self):
        if not _get_groq_api_key():
            self.skipTest('No Groq API key configured in .env')

        vendor = Vendor.objects.get(slug='janggut-laksa')
        guest = Guest.objects.create(
            email='accept.test@example.com',
            display_name='Accept Test',
            country='Japan',
            preferred_language='Japanese',
        )
        booking = Booking.objects.create(
            vendor=vendor,
            guest=guest,
            pax=2,
            booking_date=date.today() + timedelta(days=4),
            booking_time='12:30',
            special_request='Quiet corner please',
            status=Booking.STATUS_PENDING,
        )
        self.client.login(username='janggut-laksa', password='vendor123')
        resp = self.client.post(
            reverse('vendor_booking_action', kwargs={'booking_id': booking.id}),
            {'action': 'accept', 'vendor_note': '欢迎光临，我们会为您安排安静的位置。'},
        )
        self.assertEqual(resp.status_code, 302)
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.STATUS_ACCEPTED)
        self.assertTrue(booking.translated_vendor_note.strip())

    def test_it020_vendor_decline_booking(self):
        vendor = Vendor.objects.get(slug='328-katong-laksa')
        booking = Booking.objects.filter(vendor=vendor, status=Booking.STATUS_PENDING).first()
        self.assertIsNotNone(booking)
        self.client.login(username='328-katong-laksa', password='vendor123')
        resp = self.client.post(
            reverse('vendor_booking_action', kwargs={'booking_id': booking.id}),
            {'action': 'decline', 'vendor_note': 'Fully booked for this slot.'},
        )
        self.assertEqual(resp.status_code, 302)
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.STATUS_DECLINED)

    # ------------------------------------------------------------------
    # 6. AI Translation
    # ------------------------------------------------------------------

    def test_it021_vendor_sees_original_and_translation(self):
        if not _get_groq_api_key():
            self.skipTest('No Groq API key configured in .env')

        vendor = Vendor.objects.get(slug='awfully-chocolate')
        guest = Guest.objects.create(
            email='trans.vendor@example.com',
            display_name='Trans Vendor Test',
            country='Malaysia',
            preferred_language='Malay',
        )
        booking = Booking.objects.create(
            vendor=vendor,
            guest=guest,
            pax=2,
            booking_date=date.today() + timedelta(days=7),
            booking_time='14:00',
            special_request='Adakah anda mempunyai kerusi bayi?',
            status=Booking.STATUS_PENDING,
        )
        from core.utils import ensure_guest_request_translation
        ensure_guest_request_translation(booking, vendor, force=True)
        booking.refresh_from_db()
        self.assertTrue(booking.translated_request.strip())

        self.client.login(username='awfully-chocolate', password='vendor123')
        resp = self.client.get(reverse('vendor_dashboard'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Guest request (original)')
        self.assertContains(resp, booking.special_request)
        self.assertContains(resp, booking.translated_request)

    def test_it022_traveller_sees_translated_vendor_reply(self):
        if not _get_groq_api_key():
            self.skipTest('No Groq API key configured in .env')

        vendor = Vendor.objects.get(slug='janggut-laksa')
        guest = Guest.objects.create(
            email='trans.traveller@example.com',
            display_name='Trans Traveller',
            country='Korea',
            preferred_language='Korean',
        )
        booking = Booking.objects.create(
            vendor=vendor,
            guest=guest,
            pax=2,
            booking_date=date.today() + timedelta(days=5),
            booking_time='18:00',
            status=Booking.STATUS_ACCEPTED,
            vendor_note='您的座位已经准备好了。',
        )
        from core.utils import ensure_vendor_note_translation
        ensure_vendor_note_translation(booking, force=True)
        booking.refresh_from_db()
        self.assertTrue(booking.translated_vendor_note.strip())

        resp = self.client.get(reverse('booking_status', kwargs={'token': booking.cancel_token}))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, booking.translated_vendor_note)