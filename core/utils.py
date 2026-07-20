import json
import random
import time as time_module
import urllib.error
import urllib.request
from datetime import date, time, timedelta
from pathlib import Path

from django.conf import settings
from dotenv import dotenv_values
from django.db.models import Q

from .models import Guest, Vendor

MEAL_SLOTS = [
    ('breakfast', 'Breakfast', time(8, 0)),
    ('lunch', 'Lunch', time(12, 30)),
    ('dinner', 'Dinner', time(18, 30)),
]

MAX_ITINERARY_DAYS = 4
BOOKING_DATE_MAX_DAYS_AHEAD = 365

ITINERARY_SUCCESS_MSG = 'Your Singapore local food journey is ready!'
ITINERARY_INSUFFICIENT_MSG = (
    'We found only {count} vendor(s) matching your criteria, but your trip needs '
    '{slots} unique meal stops. Please broaden your search — try a different cuisine, '
    'fewer dietary filters, or shorter dates — then try again.'
)

GROQ_API_URL = 'https://api.groq.com/openai/v1/chat/completions'
GROQ_MODEL = 'GPT OSS 20B'

LANGUAGE_PROMPT_NAMES = {
    'English': 'English',
    'Chinese': 'Simplified Chinese',
    'Malay': 'Malay',
    'Tamil': 'Tamil',
    'Japanese': 'Japanese',
    'Korean': 'Korean',
}

# Contexts: guest_to_vendor | vendor_to_guest
TRANSLATION_CONTEXTS = {
    'guest_to_vendor': {
        'system': (
            'You are a translator for a restaurant booking platform. '
            'A traveller wrote a special request in any language. '
            'Translate it for the vendor. '
            'Reply with ONLY the translated text — no labels, quotes, or explanation.'
        ),
        'user_template': 'Translate this guest special request into {target_language}:\n\n{text}',
    },
    'vendor_to_guest': {
        'system': (
            'You are a translator for a restaurant booking platform. '
            'A vendor wrote a reply to a booking in their own language. '
            'Translate it for the traveller. '
            'Reply with ONLY the translated text — no labels, quotes, or explanation.'
        ),
        'user_template': 'Translate this vendor reply into {target_language}:\n\n{text}',
    },
}


def resolve_user_location(request):
    """Resolve lat/lng from query params or session; persist shared location to session."""
    lat = request.GET.get('lat')
    lng = request.GET.get('lng')
    if lat is not None and lng is not None:
        try:
            user_lat = float(lat)
            user_lng = float(lng)
            request.session['user_lat'] = user_lat
            request.session['user_lng'] = user_lng
            request.session['using_geolocation'] = True
            return user_lat, user_lng, True
        except (TypeError, ValueError):
            pass

    if request.session.get('using_geolocation'):
        try:
            return (
                float(request.session['user_lat']),
                float(request.session['user_lng']),
                True,
            )
        except (KeyError, TypeError, ValueError):
            pass

    return float(settings.DEFAULT_LAT), float(settings.DEFAULT_LNG), False


def save_user_location_to_session(request, lat, lng):
    """Store traveller-shared coordinates for discover/search continuity."""
    request.session['user_lat'] = float(lat)
    request.session['user_lng'] = float(lng)
    request.session['using_geolocation'] = True


def haversine_km(lat1, lng1, lat2, lng2):
    from math import asin, cos, radians, sin, sqrt

    lat1, lng1, lat2, lng2 = map(radians, [float(lat1), float(lng1), float(lat2), float(lng2)])
    dlat = lat2 - lat1
    dlng = lng2 - lng1
    a = sin(dlat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(dlng / 2) ** 2
    return 6371 * 2 * asin(sqrt(a))


def vendors_with_distance(vendors, user_lat, user_lng):
    result = []
    for v in vendors:
        dist = haversine_km(user_lat, user_lng, v.latitude, v.longitude)
        result.append((v, round(dist, 2)))
    result.sort(key=lambda x: x[1])
    return result


def get_nearby_vendors(lat=None, lng=None, limit=6):
    lat = lat or settings.DEFAULT_LAT
    lng = lng or settings.DEFAULT_LNG
    vendors = Vendor.objects.filter(is_active=True)
    ranked = vendors_with_distance(vendors, lat, lng)
    return ranked[:limit]


def filter_vendors(cuisine=None, price_range=None, dietary=None, search=None):
    qs = Vendor.objects.filter(is_active=True).prefetch_related('dietary_tags')
    if search:
        qs = qs.filter(
            Q(name__icontains=search)
            | Q(description__icontains=search)
            | Q(area__icontains=search)
            | Q(cuisine__icontains=search)
        )
    if cuisine:
        qs = qs.filter(cuisine__iexact=cuisine)
    if price_range:
        qs = qs.filter(price_range=price_range)
    if dietary:
        for tag in dietary:
            qs = qs.filter(dietary_tags__name=tag)
    return qs.distinct()


def vendor_matches_dietary(vendor, dietary_requirements):
    if not dietary_requirements:
        return True
    vendor_tags = {t.lower() for t in vendor.get_dietary_tags_list()}
    return all(req.lower() in vendor_tags or req.lower() == 'none' for req in dietary_requirements if req)


def itinerary_slots_needed(start_date, end_date):
    """Breakfast, lunch, and dinner for each day in the date range (inclusive)."""
    num_days = (end_date - start_date).days + 1
    return num_days * len(MEAL_SLOTS)


def itinerary_day_count(start_date, end_date):
    return (end_date - start_date).days + 1


def booking_date_range(today=None):
    """Inclusive bounds for bookable dates: today through one year ahead."""
    today = today or date.today()
    return today, today + timedelta(days=BOOKING_DATE_MAX_DAYS_AHEAD)


def _insufficient_itinerary_result(mode, start_date, end_date, pax, dietary, cuisine, pool, slots_needed):
    return {
        'error': 'insufficient_vendors',
        'matching_count': len(pool),
        'slots_needed': slots_needed,
        'mode': mode,
        'start_date': start_date.isoformat(),
        'end_date': end_date.isoformat(),
        'pax': pax,
        'dietary': dietary,
        'cuisine': cuisine or '',
    }


def _vendor_slot_dict(vendor, slot_key, slot_label, slot_time, pax, day_date):
    description = vendor.description.strip()
    if len(description) > 220:
        description = description[:217].rstrip() + '…'
    return {
        'slot': slot_key,
        'label': slot_label,
        'time': slot_time.strftime('%H:%M'),
        'vendor_id': vendor.id,
        'vendor_slug': vendor.slug,
        'vendor_name': vendor.name,
        'vendor_cuisine': vendor.cuisine,
        'vendor_area': vendor.area,
        'vendor_image': vendor.display_image,
        'vendor_rating': float(vendor.rating),
        'vendor_description': description,
        'vendor_opening_hours': vendor.opening_hours.strip(),
        'suggested_pax': pax,
        'suggested_date': day_date.isoformat(),
    }


def _assign_ai_itinerary_days(pool, start_date, end_date, pax):
    """
    Plan with AI: unique vendors only, >=1 hidden gem overall, 1 popular vendor per day.
    Returns (days_list, None) or (None, insufficient_result_dict).
    """
    num_days = itinerary_day_count(start_date, end_date)
    slots_needed = itinerary_slots_needed(start_date, end_date)
    hidden_pool = [v for v in pool if v.is_hidden_gem]
    popular_pool = [v for v in pool if v.is_popular]

    if len(pool) < slots_needed or not hidden_pool or len(popular_pool) < num_days:
        return None, {'matching_count': len(pool), 'slots_needed': slots_needed}

    used_ids = set()
    days = []
    current = start_date
    hidden_gem_placed = False

    for _ in range(num_days):
        day_popular_available = [v for v in popular_pool if v.id not in used_ids]
        if not day_popular_available:
            return None, {'matching_count': len(pool), 'slots_needed': slots_needed}

        popular_vendor = random.choice(day_popular_available)
        slot_assignments = {'lunch': popular_vendor}
        used_ids.add(popular_vendor.id)
        if popular_vendor.is_hidden_gem:
            hidden_gem_placed = True

        remaining_keys = [key for key, _, _ in MEAL_SLOTS if key != 'lunch']

        if not hidden_gem_placed:
            hidden_available = [v for v in hidden_pool if v.id not in used_ids]
            if not hidden_available:
                return None, {'matching_count': len(pool), 'slots_needed': slots_needed}
            hidden_vendor = random.choice(hidden_available)
            slot_assignments[remaining_keys[0]] = hidden_vendor
            used_ids.add(hidden_vendor.id)
            hidden_gem_placed = True
            remaining_keys = remaining_keys[1:]

        for slot_key in remaining_keys:
            available = [v for v in pool if v.id not in used_ids]
            if not available:
                return None, {'matching_count': len(pool), 'slots_needed': slots_needed}
            vendor = random.choice(available)
            slot_assignments[slot_key] = vendor
            used_ids.add(vendor.id)
            if vendor.is_hidden_gem:
                hidden_gem_placed = True

        day_slots = []
        for slot_key, slot_label, slot_time in MEAL_SLOTS:
            day_slots.append(
                _vendor_slot_dict(slot_assignments[slot_key], slot_key, slot_label, slot_time, pax, current),
            )
        days.append({
            'date': current.isoformat(),
            'date_display': current.strftime('%a, %d %b %Y'),
            'slots': day_slots,
        })
        current += timedelta(days=1)

    if not hidden_gem_placed:
        return None, {'matching_count': len(pool), 'slots_needed': slots_needed}

    return days, None


def select_vendors_for_itinerary(mode, start_date, end_date, pax=2, dietary=None, cuisine=None):
    dietary = dietary or []
    qs = Vendor.objects.filter(is_active=True).prefetch_related('dietary_tags')

    if cuisine:
        qs = qs.filter(cuisine__iexact=cuisine)

    vendors = [v for v in qs if vendor_matches_dietary(v, dietary)]
    slots_needed = itinerary_slots_needed(start_date, end_date)

    if mode == 'hidden_gems':
        pool = [v for v in vendors if v.is_hidden_gem] or vendors
    elif mode == 'favourites':
        pool = [v for v in vendors if v.is_popular] or vendors
    elif mode == 'surprise':
        pool = vendors[:]
        random.shuffle(pool)
        pool = pool or list(Vendor.objects.filter(is_active=True))
    else:
        pool = vendors[:]
        days, fail = _assign_ai_itinerary_days(pool, start_date, end_date, pax)
        if fail:
            return _insufficient_itinerary_result(
                mode, start_date, end_date, pax, dietary, cuisine, pool, fail['slots_needed'],
            )
        return {
            'mode': mode,
            'start_date': start_date.isoformat(),
            'end_date': end_date.isoformat(),
            'pax': pax,
            'dietary': dietary,
            'cuisine': cuisine or '',
            'days': days,
        }

    if not pool:
        pool = list(Vendor.objects.filter(is_active=True))

    days = []
    current = start_date
    vendor_idx = 0
    used_ids = set()

    while current <= end_date:
        day_slots = []
        for slot_key, slot_label, slot_time in MEAL_SLOTS:
            attempts = 0
            vendor = None
            while attempts < len(pool) * 2:
                candidate = pool[vendor_idx % len(pool)]
                vendor_idx += 1
                if candidate.id not in used_ids or len(used_ids) >= len(pool):
                    vendor = candidate
                    used_ids.add(candidate.id)
                    break
                attempts += 1
            if vendor is None:
                vendor = pool[vendor_idx % len(pool)]
                vendor_idx += 1

            day_slots.append(
                _vendor_slot_dict(vendor, slot_key, slot_label, slot_time, pax, current),
            )
        days.append({
            'date': current.isoformat(),
            'date_display': current.strftime('%a, %d %b %Y'),
            'slots': day_slots,
        })
        current += timedelta(days=1)

    return {
        'mode': mode,
        'start_date': start_date.isoformat(),
        'end_date': end_date.isoformat(),
        'pax': pax,
        'dietary': dietary,
        'cuisine': cuisine or '',
        'days': days,
    }


def get_or_create_guest(email, display_name, country, preferred_language='English'):
    guest, _ = Guest.objects.update_or_create(
        email=email,
        defaults={
            'display_name': display_name,
            'country': country,
            'preferred_language': preferred_language,
        },
    )
    return guest


def _prompt_language(language):
    return LANGUAGE_PROMPT_NAMES.get(language, language)


def build_translation_messages(text, target_language, context='guest_to_vendor'):
    """Build the exact Groq messages payload (for review / debugging)."""
    cfg = TRANSLATION_CONTEXTS[context]
    target = _prompt_language(target_language)
    return [
        {'role': 'system', 'content': cfg['system']},
        {
            'role': 'user',
            'content': cfg['user_template'].format(
                target_language=target,
                text=text.strip(),
            ),
        },
    ]


def is_failed_translation(source, translated):
    """True when translation is missing or a known failed fallback."""
    if not source or not str(source).strip():
        return False
    if not translated or not str(translated).strip():
        return True
    source = str(source).strip()
    translated = str(translated).strip()
    if translated.startswith('[AI'):
        return True
    if translated == source:
        return True
    return False


def _get_groq_api_key():
    """Read Groq API key from .env on each call so key updates apply without server restart."""
    env_path = Path(settings.BASE_DIR) / '.env'
    if env_path.exists():
        vals = dotenv_values(env_path)
        key = (vals.get('GROQ_API_KEY') or vals.get('AI_TRANSLATION_API_KEY') or '').strip()
        if key:
            return key
    return (
        getattr(settings, 'GROQ_API_KEY', '') or getattr(settings, 'AI_TRANSLATION_API_KEY', '')
    ).strip()


def _groq_translate(text, target_language, context='guest_to_vendor'):
    api_key = _get_groq_api_key()
    if not api_key:
        if settings.DEBUG:
            print(f'[TasteLocal] Groq translation skipped ({context}): no API key')
        return None

    messages = build_translation_messages(text, target_language, context)
    payload = json.dumps({
        'model': getattr(settings, 'GROQ_MODEL', GROQ_MODEL),
        'messages': messages,
        'max_tokens': 128,
        'temperature': 0,
    }).encode()
    headers = {
        'Authorization': f'Bearer {api_key}',
        'Content-Type': 'application/json',
        'User-Agent': 'TasteLocal/1.0',
    }

    last_exc = None
    for attempt in range(3):
        req = urllib.request.Request(GROQ_API_URL, data=payload, headers=headers, method='POST')
        try:
            with urllib.request.urlopen(req, timeout=25) as resp:
                data = json.loads(resp.read().decode())
                return data['choices'][0]['message']['content'].strip()
        except urllib.error.HTTPError as exc:
            last_exc = exc
            body = exc.read().decode(errors='replace')[:300]
            if settings.DEBUG:
                print(
                    f'[TasteLocal] Groq HTTP {exc.code} ({context}, attempt {attempt + 1}): {body}',
                )
            if exc.code in (429, 500, 502, 503) and attempt < 2:
                time_module.sleep(0.5 * (attempt + 1))
                continue
            break
        except Exception as exc:
            last_exc = exc
            if settings.DEBUG:
                print(
                    f'[TasteLocal] Groq translation failed ({context}, attempt {attempt + 1}): {exc}',
                )
            if attempt < 2:
                time_module.sleep(0.5 * (attempt + 1))
                continue
            break

    if settings.DEBUG and last_exc is not None:
        print(f'[TasteLocal] Groq translation gave up ({context}): {last_exc}')
    return None


def translate_text(text, target_language='English', context='guest_to_vendor'):
    """Translate via Groq only — never returns [AI ...] fallback strings."""
    if not text or not str(text).strip():
        return ''
    return _groq_translate(text.strip(), target_language, context) or ''


# Backwards-compatible alias
def simulate_translation(text, target_language='English'):
    return translate_text(text, target_language, context='guest_to_vendor')


def ensure_guest_request_translation(booking, vendor=None, force=False):
    """Translate traveller special request into vendor's preferred language."""
    vendor = vendor or booking.vendor
    if not booking.special_request:
        return ''
    if force or is_failed_translation(booking.special_request, booking.translated_request):
        new_text = translate_text(
            booking.special_request,
            vendor.preferred_language,
            context='guest_to_vendor',
        )
        if new_text:
            booking.translated_request = new_text
            booking.save(update_fields=['translated_request', 'updated_at'])
    return booking.translated_request


def ensure_vendor_note_translation(booking, force=False):
    """Translate vendor reply into traveller's language."""
    if not booking.vendor_note:
        return ''
    if force or is_failed_translation(booking.vendor_note, booking.translated_vendor_note):
        new_text = translate_text(
            booking.vendor_note,
            booking.guest.preferred_language,
            context='vendor_to_guest',
        )
        if new_text:
            booking.translated_vendor_note = new_text
            booking.save(update_fields=['translated_vendor_note', 'updated_at'])
    return booking.translated_vendor_note


def retranslate_all_bookings_for_vendor(vendor):
    """Re-translate all bookings after vendor language change."""
    for booking in vendor.bookings.select_related('guest').all():
        if booking.special_request:
            ensure_guest_request_translation(booking, vendor, force=True)
        if booking.vendor_note:
            ensure_vendor_note_translation(booking, force=True)


def vendor_to_map_marker(vendor):
    return {
        'id': vendor.id,
        'slug': vendor.slug,
        'name': vendor.name,
        'cuisine': vendor.cuisine,
        'rating': float(vendor.rating),
        'price_range': vendor.price_range,
        'lat': float(vendor.latitude),
        'lng': float(vendor.longitude),
        'image': vendor.display_image,
        'area': vendor.area,
    }