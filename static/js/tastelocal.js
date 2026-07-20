/**
 * TasteLocal prototype interactions
 */
(function () {
    'use strict';

    const LOCATION_STORAGE_KEY = 'tastelocal_user_location';

    const TL = {
        defaultLat: 1.3239,
        defaultLng: 103.9300,

        getCsrfToken() {
            const input = document.querySelector('[name=csrfmiddlewaretoken]');
            if (input) return input.value;
            const match = document.cookie.match(/csrftoken=([^;]+)/);
            return match ? match[1] : '';
        },

        saveLocationClient(lat, lng) {
            sessionStorage.setItem(LOCATION_STORAGE_KEY, JSON.stringify({ lat, lng }));
        },

        loadLocationClient() {
            try {
                const raw = sessionStorage.getItem(LOCATION_STORAGE_KEY);
                return raw ? JSON.parse(raw) : null;
            } catch (e) {
                return null;
            }
        },

        saveLocationServer(lat, lng) {
            return fetch('/api/location/', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCsrfToken(),
                },
                body: JSON.stringify({ lat, lng }),
            });
        },

        vendorCardHtml(v, showDistance) {
            const distanceHtml = showDistance
                ? `<p class="text-xs text-teal mt-2 tl-vendor-distance">${v.distance_km} km away</p>`
                : '';
            return `
                <a href="/vendor/${v.slug}/" class="tl-vendor-card group">
                    <div class="aspect-[4/3] overflow-hidden rounded-t-2xl">
                        <img src="${v.image}" alt="${v.name}" class="w-full h-full object-cover group-hover:scale-105 transition-transform duration-300" loading="lazy">
                    </div>
                    <div class="p-4">
                        <div class="flex justify-between items-start">
                            <h3 class="font-semibold text-navy group-hover:text-coral transition-colors">${v.name}</h3>
                            <span class="tl-rating">${v.rating}★</span>
                        </div>
                        <p class="text-sm text-navy/60 mt-1">${v.cuisine} · ${v.area}</p>
                        ${distanceHtml}
                    </div>
                </a>
            `;
        },

        initLocationNavLinks() {
            const stored = this.loadLocationClient();
            if (!stored) return;

            const appendParams = (href) => {
                try {
                    const url = new URL(href, window.location.origin);
                    if (url.pathname.includes('/discover')) {
                        url.searchParams.set('lat', stored.lat);
                        url.searchParams.set('lng', stored.lng);
                        return url.pathname + url.search;
                    }
                } catch (e) {
                    return href;
                }
                return href;
            };

            document.querySelectorAll('a[href*="/discover"]').forEach((link) => {
                link.href = appendParams(link.getAttribute('href'));
            });
        },

        initMobileMenu() {
            const btn = document.getElementById('mobile-menu-btn');
            const menu = document.getElementById('mobile-menu');
            if (btn && menu) {
                btn.addEventListener('click', () => menu.classList.toggle('hidden'));
            }
        },

        initHomeGeolocation() {
            const btn = document.getElementById('use-location-btn');
            const grid = document.getElementById('nearby-vendors-grid');
            const heading = document.getElementById('nearby-heading');
            const subheading = document.getElementById('nearby-subheading');

            if (!btn) return;

            const applyNearby = (latitude, longitude) => {
                this.saveLocationClient(latitude, longitude);
                this.saveLocationServer(latitude, longitude);

                fetch(`/api/nearby/?lat=${latitude}&lng=${longitude}`)
                    .then((r) => r.json())
                    .then((data) => {
                        if (heading) heading.textContent = 'Near You';
                        if (subheading) subheading.textContent = 'Based on your location';
                        if (grid) {
                            grid.innerHTML = data.vendors.map((v) => this.vendorCardHtml(v, true)).join('');
                        }
                        btn.innerHTML = '<svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7"/></svg> Location active';
                        this.initLocationNavLinks();
                    });
            };

            if (window.TasteLocal.usingGeolocation) {
                const stored = this.loadLocationClient();
                if (stored) {
                    btn.innerHTML = '<svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7"/></svg> Location active';
                }
            }

            btn.addEventListener('click', () => {
                if (!navigator.geolocation) {
                    alert('Geolocation is not supported. Showing East Singapore defaults.');
                    return;
                }
                btn.textContent = 'Locating…';
                navigator.geolocation.getCurrentPosition(
                    (pos) => applyNearby(pos.coords.latitude, pos.coords.longitude),
                    () => {
                        btn.textContent = 'Use my location';
                        alert('Location denied. Showing popular vendors near Bedok.');
                    }
                );
            });
        },

        initDiscoverMap(markers, lat, lng, showUserLocation) {
            const el = document.getElementById('discover-map');
            if (!el || typeof L === 'undefined') return;

            const map = L.map('discover-map').setView([lat, lng], 13);
            L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
                attribution: '&copy; OpenStreetMap',
                maxZoom: 18,
            }).addTo(map);

            const coralIcon = L.divIcon({
                className: 'tl-marker',
                html: '<div style="background:#FF6B4A;width:14px;height:14px;border-radius:50%;border:3px solid white;box-shadow:0 2px 6px rgba(0,0,0,.25)"></div>',
                iconSize: [14, 14],
                iconAnchor: [7, 7],
            });

            markers.forEach((m) => {
                L.marker([m.lat, m.lng], { icon: coralIcon })
                    .addTo(map)
                    .bindPopup(`<strong>${m.name}</strong><br>${m.cuisine} · ${m.rating}★<br><a href="/vendor/${m.slug}/">View details</a>`);
            });

            const boundsPoints = markers.map((m) => [m.lat, m.lng]);

            if (showUserLocation) {
                const userIcon = L.divIcon({
                    className: 'tl-marker-user',
                    html: '<div style="background:#2EC4B6;width:16px;height:16px;border-radius:50%;border:3px solid white;box-shadow:0 2px 8px rgba(0,0,0,.3)"></div>',
                    iconSize: [16, 16],
                    iconAnchor: [8, 8],
                });
                L.marker([lat, lng], { icon: userIcon })
                    .addTo(map)
                    .bindPopup('<strong>Your location</strong>');
                boundsPoints.push([lat, lng]);
            }

            if (boundsPoints.length) {
                const bounds = L.latLngBounds(boundsPoints);
                map.fitBounds(bounds.pad(0.15));
            }

            document.querySelectorAll('.tl-list-card').forEach((card) => {
                card.addEventListener('mouseenter', () => {
                    const id = parseInt(card.dataset.vendorId, 10);
                    const m = markers.find((x) => x.id === id);
                    if (m) map.panTo([m.lat, m.lng]);
                });
            });
        },

        initItineraryDateLimits(maxDays = 4) {
            const startInput = document.querySelector('[data-itinerary-start]');
            const endInput = document.querySelector('[data-itinerary-end]');
            if (!startInput || !endInput) return;

            const today = new Date();
            const pad = (n) => String(n).padStart(2, '0');
            const toIso = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;

            const todayIso = toIso(today);
            startInput.min = todayIso;
            endInput.min = todayIso;

            const syncEndBounds = () => {
                const startVal = startInput.value;
                if (!startVal) {
                    endInput.min = todayIso;
                    endInput.removeAttribute('max');
                    return;
                }
                const startDate = new Date(`${startVal}T00:00:00`);
                const maxEnd = new Date(startDate);
                maxEnd.setDate(maxEnd.getDate() + maxDays - 1);
                endInput.min = startVal;
                endInput.max = toIso(maxEnd);
                if (endInput.value && endInput.value < endInput.min) {
                    endInput.value = endInput.min;
                }
                if (endInput.value && endInput.value > endInput.max) {
                    endInput.value = endInput.max;
                }
            };

            startInput.addEventListener('change', syncEndBounds);
            endInput.addEventListener('change', syncEndBounds);
            syncEndBounds();
        },

        initItineraryTabs() {
            const container = document.querySelector('[data-active-tab]');
            const tabs = document.querySelectorAll('[data-tab]');
            const panels = { quick: document.getElementById('tab-quick'), ai: document.getElementById('tab-ai') };

            const activate = (target) => {
                tabs.forEach((t) => {
                    t.classList.toggle('tl-tab-active', t.dataset.tab === target);
                });
                Object.entries(panels).forEach(([key, panel]) => {
                    if (panel) panel.classList.toggle('hidden', key !== target);
                });
            };

            const initial = container?.dataset.activeTab;
            if (initial && panels[initial]) {
                activate(initial);
            }

            tabs.forEach((tab) => {
                tab.addEventListener('click', () => activate(tab.dataset.tab));
            });
        },

        initItinerarySlotExpand() {
            const slots = document.querySelectorAll('.tl-itinerary-slot');
            slots.forEach((slot) => {
                const triggers = slot.querySelectorAll('.tl-itinerary-expand-trigger');
                const panel = slot.querySelector('.tl-itinerary-slot-details');
                if (!triggers.length || !panel) return;

                const toggle = () => {
                    const isOpen = panel.classList.contains('is-open');
                    if (isOpen) {
                        panel.classList.remove('is-open');
                        panel.hidden = true;
                        triggers.forEach((t) => t.setAttribute('aria-expanded', 'false'));
                    } else {
                        document.querySelectorAll('.tl-itinerary-slot-details.is-open').forEach((openPanel) => {
                            openPanel.classList.remove('is-open');
                            openPanel.hidden = true;
                            openPanel.closest('.tl-itinerary-slot')
                                ?.querySelectorAll('.tl-itinerary-expand-trigger')
                                .forEach((t) => t.setAttribute('aria-expanded', 'false'));
                        });
                        panel.hidden = false;
                        requestAnimationFrame(() => panel.classList.add('is-open'));
                        triggers.forEach((t) => t.setAttribute('aria-expanded', 'true'));
                    }
                };

                triggers.forEach((trigger) => {
                    trigger.addEventListener('click', (e) => {
                        e.preventDefault();
                        toggle();
                    });
                });
            });
        },

        initProfileImagePreview() {
            const input = document.getElementById('id_image');
            const preview = document.getElementById('profile-image-preview');
            if (!input) return;

            input.addEventListener('change', () => {
                const file = input.files && input.files[0];
                if (!file) return;
                const reader = new FileReader();
                reader.onload = (e) => {
                    if (preview) {
                        preview.src = e.target.result;
                    } else {
                        const img = document.createElement('img');
                        img.id = 'profile-image-preview';
                        img.src = e.target.result;
                        img.className = 'w-full max-w-xs h-40 object-cover rounded-xl border border-cream-dark mb-3';
                        img.alt = 'Photo preview';
                        input.parentNode.insertBefore(img, input);
                    }
                };
                reader.readAsDataURL(file);
            });
        },

        initBookingTranslation() {
            const textarea = document.querySelector('[name="special_request"]');
            const langSelect = document.querySelector('[name="preferred_language"]');
            const preview = document.getElementById('translation-preview');
            const origEl = document.getElementById('trans-original');
            const transEl = document.getElementById('trans-translated');
            if (!textarea || !preview) return;

            let debounce;
            const translate = () => {
                const text = textarea.value.trim();
                const language = langSelect ? langSelect.value : 'English';
                if (!text) {
                    preview.classList.add('hidden');
                    return;
                }
                fetch('/api/translate/', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-CSRFToken': this.getCsrfToken(),
                    },
                    body: JSON.stringify({ text, language }),
                })
                    .then((r) => r.json())
                    .then((data) => {
                        origEl.textContent = data.original;
                        transEl.textContent = data.translated;
                        preview.classList.remove('hidden');
                    });
            };

            textarea.addEventListener('input', () => {
                clearTimeout(debounce);
                debounce = setTimeout(translate, 500);
            });
            if (langSelect) langSelect.addEventListener('change', translate);
        },
    };

    document.addEventListener('DOMContentLoaded', () => {
        TL.initMobileMenu();
        TL.initLocationNavLinks();
    });
    window.TasteLocal = TL;
})();