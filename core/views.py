import json
from datetime import date, datetime, timedelta

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST

from .forms import (
    BookingForm, ItineraryAIForm, ItineraryEmailForm, ReviewForm,
    VendorProfileForm, VendorResponseForm,
)
from .models import Booking, Guest, Itinerary, Review, Vendor
from .forms import DIETARY_CHOICES
from .utils import (
    ITINERARY_INSUFFICIENT_MSG,
    ITINERARY_SUCCESS_MSG,
    MAX_ITINERARY_DAYS,
    ensure_guest_request_translation,
    ensure_vendor_note_translation,
    filter_vendors,
    get_nearby_vendors,
    get_or_create_guest,
    retranslate_all_bookings_for_vendor,
    resolve_user_location,
    save_user_location_to_session,
    select_vendors_for_itinerary,
    translate_text,
    vendor_to_map_marker,
    vendors_with_distance,
)


@ensure_csrf_cookie
def home(request):
    user_lat, user_lng, using_geolocation = resolve_user_location(request)

    nearby = get_nearby_vendors(user_lat, user_lng, limit=6)

    return render(request, 'core/home.html', {
        'nearby_vendors': nearby,
        'using_geolocation': using_geolocation,
        'default_lat': settings.DEFAULT_LAT,
        'default_lng': settings.DEFAULT_LNG,
        'default_area': settings.DEFAULT_AREA,
    })


@ensure_csrf_cookie
def discover(request):
    search = request.GET.get('q', '').strip()
    cuisine = request.GET.get('cuisine', '')
    price_range = request.GET.get('price', '')
    dietary = request.GET.getlist('dietary')

    vendors = filter_vendors(
        cuisine=cuisine or None,
        price_range=price_range or None,
        dietary=dietary or None,
        search=search or None,
    )

    user_lat, user_lng, using_geolocation = resolve_user_location(request)

    vendors_ranked = vendors_with_distance(vendors, user_lat, user_lng)
    map_markers = [vendor_to_map_marker(v) for v, _ in vendors_ranked]
    cuisines = Vendor.objects.filter(is_active=True).values_list('cuisine', flat=True).distinct()

    return render(request, 'core/discover.html', {
        'vendors': vendors_ranked,
        'map_markers_json': json.dumps(map_markers),
        'search': search,
        'selected_cuisine': cuisine,
        'selected_price': price_range,
        'selected_dietary': dietary,
        'cuisines': sorted(set(cuisines)),
        'dietary_choices': DIETARY_CHOICES,
        'user_lat': user_lat,
        'user_lng': user_lng,
        'using_geolocation': using_geolocation,
        'default_area': settings.DEFAULT_AREA,
    })


def vendor_detail(request, slug):
    vendor = get_object_or_404(Vendor, slug=slug, is_active=True)
    reviews = vendor.reviews.all()[:10]
    return render(request, 'core/vendor_detail.html', {
        'vendor': vendor,
        'reviews': reviews,
    })


def itinerary_planner(request):
    if request.GET.get('new'):
        request.session.pop('itinerary', None)
        request.session.pop('itinerary_mode_label', None)
        request.session.pop('itinerary_plan_type', None)
        request.session.pop('itinerary_quick_start_tag', None)

    active_tab = request.GET.get('tab', 'quick')
    if active_tab not in ('quick', 'ai'):
        active_tab = 'quick'

    return render(request, 'core/itinerary.html', {
        'ai_form': ItineraryAIForm(),
        'itinerary': request.session.get('itinerary'),
        'mode_label': request.session.get('itinerary_mode_label', ''),
        'email_form': ItineraryEmailForm(),
        'active_tab': active_tab,
        'max_itinerary_days': MAX_ITINERARY_DAYS,
    })


@require_POST
def itinerary_quick_start(request):
    mode = request.POST.get('mode', 'surprise')
    mode_labels = {
        'hidden_gems': 'Hidden Gems',
        'favourites': "Everyone's Favourites",
        'surprise': 'Surprise Me',
    }
    start = date.today()
    end = start + timedelta(days=2)

    itinerary = select_vendors_for_itinerary(mode, start, end)
    request.session['itinerary'] = itinerary
    request.session['itinerary_mode_label'] = mode_labels.get(mode, 'Quick Start')
    request.session['itinerary_plan_type'] = Itinerary.PLAN_QUICK_START
    request.session['itinerary_quick_start_tag'] = mode_labels.get(mode, '')
    messages.success(request, ITINERARY_SUCCESS_MSG)
    return redirect('itinerary_planner')


@require_POST
def itinerary_ai(request):
    form = ItineraryAIForm(request.POST)
    if not form.is_valid():
        if form.non_field_errors():
            for err in form.non_field_errors():
                messages.error(request, err)
        else:
            messages.error(request, 'Please check your itinerary preferences.')
        return render(request, 'core/itinerary.html', {
            'ai_form': form,
            'itinerary': request.session.get('itinerary'),
            'mode_label': request.session.get('itinerary_mode_label', ''),
            'email_form': ItineraryEmailForm(),
            'active_tab': 'ai',
            'max_itinerary_days': MAX_ITINERARY_DAYS,
        })

    data = form.cleaned_data

    itinerary = select_vendors_for_itinerary(
        'ai',
        data['start_date'],
        data['end_date'],
        pax=data['pax'],
        dietary=data['dietary'],
        cuisine=data['cuisine'] or None,
    )
    if itinerary.get('error') == 'insufficient_vendors':
        messages.warning(
            request,
            ITINERARY_INSUFFICIENT_MSG.format(
                count=itinerary['matching_count'],
                slots=itinerary['slots_needed'],
            ),
        )
        return render(request, 'core/itinerary.html', {
            'ai_form': form,
            'itinerary': None,
            'mode_label': '',
            'email_form': ItineraryEmailForm(),
            'active_tab': 'ai',
            'ai_insufficient': True,
            'max_itinerary_days': MAX_ITINERARY_DAYS,
        })

    request.session['itinerary'] = itinerary
    request.session['itinerary_mode_label'] = 'Plan with AI'
    request.session['itinerary_plan_type'] = Itinerary.PLAN_WITH_AI
    request.session['itinerary_quick_start_tag'] = None
    messages.success(request, ITINERARY_SUCCESS_MSG)
    return redirect('itinerary_planner')


@require_POST
def itinerary_regenerate(request):
    itinerary = request.session.get('itinerary')
    if not itinerary:
        return redirect('itinerary_planner')

    start = datetime.fromisoformat(itinerary['start_date']).date()
    end = datetime.fromisoformat(itinerary['end_date']).date()
    mode = itinerary.get('mode', 'surprise')

    new_itinerary = select_vendors_for_itinerary(
        mode, start, end,
        pax=itinerary.get('pax', 2),
        dietary=itinerary.get('dietary'),
        cuisine=itinerary.get('cuisine') or None,
    )
    if new_itinerary.get('error') == 'insufficient_vendors':
        messages.warning(
            request,
            ITINERARY_INSUFFICIENT_MSG.format(
                count=new_itinerary['matching_count'],
                slots=new_itinerary['slots_needed'],
            ),
        )
        return redirect('itinerary_planner')
    request.session['itinerary'] = new_itinerary
    messages.info(request, 'Itinerary regenerated with fresh picks!')
    return redirect('itinerary_planner')


@require_POST
def itinerary_email(request):
    itinerary = request.session.get('itinerary')
    if not itinerary:
        messages.error(request, 'Generate an itinerary first.')
        return redirect('itinerary_planner')

    form = ItineraryEmailForm(request.POST)
    if not form.is_valid():
        messages.error(request, 'Please provide valid contact details.')
        return redirect('itinerary_planner')

    data = form.cleaned_data
    guest = get_or_create_guest(
        data['email'], data['name'], 'Not specified',
    )

    plan_type = request.session.get('itinerary_plan_type', Itinerary.PLAN_QUICK_START)
    start = datetime.fromisoformat(itinerary['start_date']).date() if itinerary.get('start_date') else None
    end = datetime.fromisoformat(itinerary['end_date']).date() if itinerary.get('end_date') else None

    Itinerary.objects.create(
        guest=guest,
        plan_type=plan_type,
        quick_start_tag=request.session.get('itinerary_quick_start_tag'),
        number_of_pax=itinerary.get('pax'),
        start_date=start,
        end_date=end,
        preferred_cuisine=itinerary.get('cuisine') or None,
        itinerary_data=itinerary,
        email_sent=True,
    )
    messages.success(
        request,
        f'Itinerary emailed to {data["email"]}! (Simulated)',
    )
    return redirect('itinerary_planner')


def book_vendor(request, slug):
    vendor = get_object_or_404(Vendor, slug=slug, is_active=True)
    initial = {}
    if request.GET.get('date'):
        initial['booking_date'] = request.GET.get('date')
    if request.GET.get('time'):
        initial['booking_time'] = request.GET.get('time')
    if request.GET.get('pax'):
        try:
            initial['pax'] = int(request.GET.get('pax'))
        except ValueError:
            pass

    if request.method == 'POST':
        form = BookingForm(request.POST)
        if form.is_valid():
            data = form.cleaned_data
            guest = get_or_create_guest(
                data['email'],
                data['display_name'],
                data['country'],
                data['your_language'],
            )
            special_request = data.get('special_request', '')
            booking = Booking.objects.create(
                vendor=vendor,
                guest=guest,
                pax=data['pax'],
                booking_date=data['booking_date'],
                booking_time=data['booking_time'],
                special_request=special_request,
                translated_request='',
            )
            if special_request:
                ensure_guest_request_translation(booking, vendor, force=True)
            request.session['last_booking_id'] = booking.id
            return redirect('booking_confirmation', booking_id=booking.id)
    else:
        form = BookingForm(initial=initial)

    return render(request, 'core/booking.html', {
        'vendor': vendor,
        'form': form,
        'prefill': initial,
    })


def booking_confirmation(request, booking_id):
    booking = get_object_or_404(Booking.objects.select_related('guest', 'vendor'), id=booking_id)
    if booking.special_request:
        ensure_guest_request_translation(booking, booking.vendor, force=True)
        booking.refresh_from_db()
    cancel_url = request.build_absolute_uri(f'/booking/cancel/{booking.cancel_token}/')
    status_url = request.build_absolute_uri(f'/booking/status/{booking.cancel_token}/')
    return render(request, 'core/booking_confirmation.html', {
        'booking': booking,
        'cancel_url': cancel_url,
        'status_url': status_url,
    })


def booking_status(request, token):
    booking = get_object_or_404(
        Booking.objects.select_related('guest', 'vendor'),
        cancel_token=token,
    )
    review_url = None
    if booking.can_leave_review and booking.review_token:
        review_url = request.build_absolute_uri(f'/booking/review/{booking.review_token}/')
    existing_review = Review.objects.filter(
        vendor=booking.vendor, guest=booking.guest,
    ).exists()
    vendor_reply = ensure_vendor_note_translation(booking, force=True)
    reply_translated = bool(
        vendor_reply and not vendor_reply.startswith('[AI'),
    )
    return render(request, 'core/booking_complete.html', {
        'booking': booking,
        'review_url': review_url,
        'existing_review': existing_review,
        'vendor_reply': vendor_reply,
        'reply_translated': reply_translated,
        'cancel_url': request.build_absolute_uri(f'/booking/cancel/{booking.cancel_token}/'),
    })


def leave_review(request, token):
    booking = get_object_or_404(
        Booking.objects.select_related('guest', 'vendor'),
        review_token=token,
    )
    if not booking.can_leave_review:
        messages.error(request, 'Reviews are only available after your booking is accepted.')
        return redirect('home')

    existing = Review.objects.filter(vendor=booking.vendor, guest=booking.guest).first()
    if existing:
        messages.info(request, 'You have already reviewed this vendor.')
        return render(request, 'core/leave_review.html', {
            'booking': booking,
            'existing_review': existing,
            'submitted': True,
        })

    if request.method == 'POST':
        form = ReviewForm(request.POST)
        if form.is_valid():
            Review.objects.create(
                vendor=booking.vendor,
                guest=booking.guest,
                author_name=booking.guest.display_name,
                country=booking.guest.country,
                rating=int(form.cleaned_data['rating']),
                comment=form.cleaned_data.get('comment', ''),
            )
            booking.vendor.refresh_from_db()
            messages.success(request, 'Thank you! Your review has been published.')
            return render(request, 'core/leave_review.html', {
                'booking': booking,
                'submitted': True,
                'vendor_rating': booking.vendor.rating,
                'vendor_review_count': booking.vendor.review_count,
            })
    else:
        form = ReviewForm()

    return render(request, 'core/leave_review.html', {
        'booking': booking,
        'form': form,
        'submitted': False,
    })


def cancel_booking(request, token):
    booking = get_object_or_404(
        Booking.objects.select_related('guest', 'vendor'),
        cancel_token=token,
    )
    if booking.status == Booking.STATUS_CANCELLED:
        already = True
    else:
        already = False
        if request.method == 'POST':
            booking.status = Booking.STATUS_CANCELLED
            booking.save()
            messages.success(request, 'Your booking has been cancelled.')
            return render(request, 'core/cancel_booking.html', {
                'booking': booking,
                'cancelled': True,
            })
    return render(request, 'core/cancel_booking.html', {
        'booking': booking,
        'cancelled': already,
    })


class VendorLoginView(LoginView):
    template_name = 'core/vendor_login.html'
    redirect_authenticated_user = True


def _get_vendor_for_user(request):
    try:
        return request.user.vendor_profile
    except Vendor.DoesNotExist:
        return None


@login_required
def vendor_dashboard(request):
    vendor = _get_vendor_for_user(request)
    if not vendor:
        messages.error(request, 'No vendor profile linked to this account.')
        return redirect('home')

    active_tab = request.GET.get('tab', 'bookings')
    profile_form = VendorProfileForm(instance=vendor)
    bookings_qs = vendor.bookings.select_related('guest').all()
    pending_count = bookings_qs.filter(status=Booking.STATUS_PENDING).count()
    bookings = list(bookings_qs)
    for booking in bookings:
        if booking.special_request:
            ensure_guest_request_translation(booking, vendor)
        if booking.vendor_note:
            ensure_vendor_note_translation(booking)
    reviews = vendor.reviews.all()[:10]

    return render(request, 'core/vendor_dashboard.html', {
        'vendor': vendor,
        'bookings': bookings,
        'reviews': reviews,
        'pending_count': pending_count,
        'response_form': VendorResponseForm(),
        'profile_form': profile_form,
        'active_tab': active_tab,
        'dietary_choices': profile_form.fields['dietary'].choices,
    })


@login_required
@require_POST
def vendor_profile_update(request):
    vendor = _get_vendor_for_user(request)
    if not vendor:
        messages.error(request, 'No vendor profile linked to this account.')
        return redirect('home')

    form = VendorProfileForm(request.POST, request.FILES, instance=vendor)
    if form.is_valid():
        old_language = vendor.preferred_language
        form.save()
        vendor.refresh_from_db()
        if vendor.preferred_language != old_language:
            retranslate_all_bookings_for_vendor(vendor)
            messages.success(
                request,
                f'Profile updated. Existing bookings re-translated to {vendor.preferred_language}.',
            )
        else:
            messages.success(request, 'Your stall profile has been updated.')
        return redirect(reverse('vendor_dashboard') + '?tab=profile')

    messages.error(request, 'Please correct the errors below.')
    bookings_qs = vendor.bookings.select_related('guest').all()
    pending_count = bookings_qs.filter(status=Booking.STATUS_PENDING).count()
    bookings = list(bookings_qs)
    reviews = vendor.reviews.all()[:10]
    return render(request, 'core/vendor_dashboard.html', {
        'vendor': vendor,
        'bookings': bookings,
        'reviews': reviews,
        'pending_count': pending_count,
        'response_form': VendorResponseForm(),
        'profile_form': form,
        'active_tab': 'profile',
        'dietary_choices': form.fields['dietary'].choices,
    })


@login_required
@require_POST
def vendor_booking_action(request, booking_id):
    vendor = get_object_or_404(Vendor, vendor_user=request.user)
    booking = get_object_or_404(Booking, id=booking_id, vendor=vendor)
    form = VendorResponseForm(request.POST)

    if form.is_valid():
        action = form.cleaned_data['action']
        note = form.cleaned_data['vendor_note']
        booking.status = Booking.STATUS_ACCEPTED if action == 'accept' else Booking.STATUS_DECLINED
        booking.vendor_note = note
        booking.translated_vendor_note = ''
        if action == 'accept':
            booking.ensure_review_token()
        booking.save()
        if note:
            ensure_vendor_note_translation(booking, force=True)
        if action == 'accept':
            review_url = request.build_absolute_uri(f'/booking/review/{booking.review_token}/')
            messages.success(
                request,
                f'Booking accepted. Simulated completion email sent to {booking.guest.email} '
                f'with review link: {review_url}',
            )
        else:
            messages.success(request, 'Booking declined successfully.')

    return redirect('vendor_dashboard')


@require_POST
def api_save_location(request):
    """Persist traveller-shared coordinates to session for discover/search continuity."""
    try:
        body = json.loads(request.body)
        lat = float(body['lat'])
        lng = float(body['lng'])
    except (json.JSONDecodeError, KeyError, TypeError, ValueError):
        return JsonResponse({'error': 'Invalid coordinates'}, status=400)

    save_user_location_to_session(request, lat, lng)
    return JsonResponse({'ok': True, 'lat': lat, 'lng': lng})


@require_GET
def api_nearby(request):
    try:
        lat = float(request.GET.get('lat', settings.DEFAULT_LAT))
        lng = float(request.GET.get('lng', settings.DEFAULT_LNG))
    except ValueError:
        lat, lng = settings.DEFAULT_LAT, settings.DEFAULT_LNG

    save_user_location_to_session(request, lat, lng)
    nearby = get_nearby_vendors(lat, lng, limit=8)
    data = [{
        'id': v.id,
        'slug': v.slug,
        'name': v.name,
        'cuisine': v.cuisine,
        'rating': float(v.rating),
        'area': v.area,
        'distance_km': d,
        'image': v.display_image,
    } for v, d in nearby]
    return JsonResponse({'vendors': data, 'lat': lat, 'lng': lng})


@require_POST
def api_translate(request):
    try:
        body = json.loads(request.body)
        text = body.get('text', '')
        language = body.get('language', 'English')
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    translated = translate_text(text, language)
    return JsonResponse({
        'original': text,
        'translated': translated,
        'language': language,
    })


def privacy_policy(request):
    return render(request, 'core/privacy_policy.html')


def terms_of_use(request):
    return render(request, 'core/terms_of_use.html')