from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from django.contrib.auth.models import User
from django.utils.html import format_html

from .models import Booking, DietaryTag, Guest, Itinerary, Review, Vendor, VendorDietaryTag


admin.site.site_header = 'TasteLocal Administration'
admin.site.site_title = 'TasteLocal Admin'
admin.site.index_title = 'East Singapore Food Platform'


@admin.register(DietaryTag)
class DietaryTagAdmin(admin.ModelAdmin):
    list_display = ['name']
    search_fields = ['name']
    ordering = ['name']


class VendorDietaryTagInline(admin.TabularInline):
    model = VendorDietaryTag
    extra = 1
    autocomplete_fields = ['dietary_tag']


class BookingInline(admin.TabularInline):
    model = Booking
    extra = 0
    fields = ['guest', 'booking_date', 'booking_time', 'pax', 'status']
    readonly_fields = ['guest', 'booking_date', 'booking_time', 'pax', 'status']
    can_delete = False
    show_change_link = True
    max_num = 10
    ordering = ['-booking_date']


class ReviewInline(admin.TabularInline):
    model = Review
    extra = 0
    fields = ['author_name', 'rating', 'comment', 'created_at']
    readonly_fields = ['author_name', 'rating', 'comment', 'created_at']
    can_delete = True
    show_change_link = True
    max_num = 10


@admin.register(Vendor)
class VendorAdmin(admin.ModelAdmin):
    list_display = [
        'name', 'area', 'cuisine', 'price_range', 'preferred_language',
        'rating', 'review_count', 'is_active', 'is_popular', 'is_hidden_gem', 'image_preview',
    ]
    list_filter = [
        'cuisine', 'area', 'price_range', 'preferred_language',
        'is_popular', 'is_hidden_gem', 'is_active',
    ]
    list_editable = ['is_active', 'is_popular', 'is_hidden_gem']
    prepopulated_fields = {'slug': ('name',)}
    search_fields = ['name', 'slug', 'area', 'cuisine', 'address', 'tagline']
    readonly_fields = ['rating', 'review_count', 'created_at', 'updated_at', 'image_preview']
    autocomplete_fields = ['vendor_user']
    inlines = [VendorDietaryTagInline, BookingInline, ReviewInline]
    actions = ['activate_vendors', 'deactivate_vendors']

    fieldsets = (
        ('Basic information', {
            'fields': ('name', 'slug', 'tagline', 'description', 'cuisine', 'price_range'),
        }),
        ('Location & hours', {
            'fields': ('address', 'area', 'latitude', 'longitude', 'opening_hours'),
        }),
        ('Media & links', {
            'fields': ('image', 'image_url', 'image_preview', 'google_reviews_url'),
        }),
        ('Vendor portal', {
            'fields': ('vendor_user', 'preferred_language'),
            'description': 'Link a Django user account for vendor portal login. Vendor slugs use password vendor123 when seeded.',
        }),
        ('Discovery flags', {
            'fields': ('is_hidden_gem', 'is_popular', 'is_active'),
        }),
        ('Ratings (auto-calculated from reviews)', {
            'fields': ('rating', 'review_count'),
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',),
        }),
    )

    @admin.display(description='Image')
    def image_preview(self, obj):
        url = obj.display_image
        if not url:
            return '—'
        return format_html('<img src="{}" style="max-height:60px;border-radius:6px;" />', url)

    @admin.action(description='Activate selected vendors')
    def activate_vendors(self, request, queryset):
        updated = queryset.update(is_active=True)
        self.message_user(request, f'{updated} vendor(s) activated.')

    @admin.action(description='Deactivate selected vendors')
    def deactivate_vendors(self, request, queryset):
        updated = queryset.update(is_active=False)
        self.message_user(request, f'{updated} vendor(s) deactivated.')


class BookingInlineForGuest(admin.TabularInline):
    model = Booking
    extra = 0
    fields = ['vendor', 'booking_date', 'status']
    show_change_link = True


@admin.register(Guest)
class GuestAdmin(admin.ModelAdmin):
    list_display = ['display_name', 'email', 'country', 'preferred_language', 'opt_in_future_updates', 'created_at']
    list_filter = ['country', 'preferred_language', 'opt_in_future_updates']
    search_fields = ['display_name', 'email', 'country']
    readonly_fields = ['created_at', 'updated_at']
    inlines = [BookingInlineForGuest]


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = [
        'id', 'guest', 'vendor', 'booking_date', 'booking_time',
        'pax', 'status', 'has_translation', 'created_at',
    ]
    list_filter = ['status', 'booking_date', 'vendor__area', 'vendor__cuisine']
    search_fields = [
        'guest__display_name', 'guest__email', 'vendor__name',
        'special_request', 'translated_request', 'vendor_note',
    ]
    raw_id_fields = ['guest', 'vendor']
    readonly_fields = ['cancel_token', 'review_token', 'created_at', 'updated_at']
    date_hierarchy = 'booking_date'
    actions = ['mark_accepted', 'mark_declined', 'mark_cancelled']

    fieldsets = (
        ('Booking details', {
            'fields': ('vendor', 'guest', 'pax', 'booking_date', 'booking_time', 'status'),
        }),
        ('Guest request & translation', {
            'fields': ('special_request', 'translated_request'),
        }),
        ('Vendor reply & translation', {
            'fields': ('vendor_note', 'translated_vendor_note'),
        }),
        ('Tokens', {
            'fields': ('cancel_token', 'review_token'),
            'classes': ('collapse',),
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',),
        }),
    )

    @admin.display(boolean=True, description='Translated')
    def has_translation(self, obj):
        return bool(obj.translated_request or obj.translated_vendor_note)

    @admin.action(description='Mark selected bookings as Accepted')
    def mark_accepted(self, request, queryset):
        updated = queryset.update(status=Booking.STATUS_ACCEPTED)
        self.message_user(request, f'{updated} booking(s) marked accepted.')

    @admin.action(description='Mark selected bookings as Declined')
    def mark_declined(self, request, queryset):
        updated = queryset.update(status=Booking.STATUS_DECLINED)
        self.message_user(request, f'{updated} booking(s) marked declined.')

    @admin.action(description='Mark selected bookings as Cancelled')
    def mark_cancelled(self, request, queryset):
        updated = queryset.update(status=Booking.STATUS_CANCELLED)
        self.message_user(request, f'{updated} booking(s) marked cancelled.')


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ['author_name', 'vendor', 'rating', 'country', 'guest', 'created_at']
    list_filter = ['rating', 'country', 'vendor__area']
    search_fields = ['author_name', 'vendor__name', 'comment', 'guest__email']
    raw_id_fields = ['vendor', 'guest']
    readonly_fields = ['created_at']


@admin.register(Itinerary)
class ItineraryAdmin(admin.ModelAdmin):
    list_display = [
        'guest', 'plan_type', 'quick_start_tag', 'start_date', 'end_date',
        'number_of_pax', 'email_sent', 'created_at',
    ]
    list_filter = ['plan_type', 'email_sent', 'preferred_cuisine']
    search_fields = ['guest__display_name', 'guest__email']
    raw_id_fields = ['guest']
    readonly_fields = ['created_at']


admin.site.unregister(User)


@admin.register(User)
class TasteLocalUserAdmin(DjangoUserAdmin):
    list_display = ['username', 'email', 'is_staff', 'is_superuser', 'is_active', 'last_login']
    list_filter = ['is_staff', 'is_superuser', 'is_active']
    search_fields = ['username', 'email', 'first_name', 'last_name']