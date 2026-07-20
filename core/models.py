import uuid
from decimal import Decimal

from django.contrib.auth.models import User
from django.db import models
from django.db.models import Avg


class DietaryTag(models.Model):
    name = models.CharField(max_length=50, unique=True)

    def __str__(self):
        return self.name


class Vendor(models.Model):
    PRICE_CHOICES = [
        ('$', 'Budget-friendly'),
        ('$$', 'Moderate'),
        ('$$$', 'Premium'),
    ]

    name = models.CharField(max_length=200)
    slug = models.SlugField(unique=True)
    tagline = models.CharField(max_length=255, blank=True)
    description = models.TextField()
    cuisine = models.CharField(max_length=100)
    price_range = models.CharField(max_length=3, choices=PRICE_CHOICES, default='$$')

    address = models.CharField(max_length=300)
    area = models.CharField(max_length=100)
    latitude = models.DecimalField(max_digits=9, decimal_places=6)
    longitude = models.DecimalField(max_digits=9, decimal_places=6)
    opening_hours = models.TextField()

    image = models.ImageField(upload_to='vendors/', blank=True, null=True)
    image_url = models.URLField(max_length=500, blank=True)
    google_reviews_url = models.URLField(max_length=500, blank=True)

    rating = models.DecimalField(max_digits=3, decimal_places=1, default=4.5)
    review_count = models.PositiveIntegerField(default=0)

    preferred_language = models.CharField(max_length=50, default='English')

    is_hidden_gem = models.BooleanField(default=False)
    is_popular = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    vendor_user = models.OneToOneField(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name='vendor_profile'
    )

    dietary_tags = models.ManyToManyField(DietaryTag, through='VendorDietaryTag', blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name

    def get_dietary_tags_list(self):
        return [tag.name for tag in self.dietary_tags.all()]

    @property
    def display_image(self):
        if self.image:
            return self.image.url
        return self.image_url or ''

    def recalculate_rating(self):
        agg = self.reviews.aggregate(avg=Avg('rating'), count=models.Count('id'))
        avg = agg['avg']
        count = agg['count'] or 0
        self.review_count = count
        self.rating = Decimal(str(round(avg, 1))) if avg is not None else Decimal('0.0')
        self.save(update_fields=['rating', 'review_count', 'updated_at'])


class VendorDietaryTag(models.Model):
    vendor = models.ForeignKey(Vendor, on_delete=models.CASCADE)
    dietary_tag = models.ForeignKey(DietaryTag, on_delete=models.CASCADE)

    class Meta:
        unique_together = ('vendor', 'dietary_tag')


class Guest(models.Model):
    email = models.EmailField(unique=True)
    display_name = models.CharField(max_length=150)
    country = models.CharField(max_length=100)
    preferred_language = models.CharField(max_length=50, default='English')
    opt_in_future_updates = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.display_name


class Booking(models.Model):
    STATUS_PENDING = 'pending'
    STATUS_ACCEPTED = 'accepted'
    STATUS_DECLINED = 'declined'
    STATUS_CANCELLED = 'cancelled'
    STATUS_CHOICES = [
        (STATUS_PENDING, 'Pending'),
        (STATUS_ACCEPTED, 'Accepted'),
        (STATUS_DECLINED, 'Declined'),
        (STATUS_CANCELLED, 'Cancelled'),
    ]

    vendor = models.ForeignKey(Vendor, on_delete=models.CASCADE, related_name='bookings')
    guest = models.ForeignKey(Guest, on_delete=models.CASCADE, related_name='bookings')

    pax = models.PositiveIntegerField(default=2)
    booking_date = models.DateField()
    booking_time = models.TimeField()
    special_request = models.TextField(blank=True)
    translated_request = models.TextField(blank=True)

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING)
    cancel_token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    review_token = models.UUIDField(null=True, blank=True, unique=True, editable=False)
    vendor_note = models.TextField(blank=True)
    translated_vendor_note = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.guest.display_name} @ {self.vendor.name} ({self.status})'

    def ensure_review_token(self):
        if not self.review_token:
            self.review_token = uuid.uuid4()
            self.save(update_fields=['review_token', 'updated_at'])
        return self.review_token

    @property
    def can_leave_review(self):
        return self.status == self.STATUS_ACCEPTED


class Review(models.Model):
    vendor = models.ForeignKey(Vendor, on_delete=models.CASCADE, related_name='reviews')
    guest = models.ForeignKey(Guest, on_delete=models.CASCADE, related_name='reviews', null=True, blank=True)
    author_name = models.CharField(max_length=100)
    country = models.CharField(max_length=100, blank=True)
    rating = models.PositiveSmallIntegerField()
    comment = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.author_name} — {self.rating}★'


class Itinerary(models.Model):
    PLAN_QUICK_START = 'Quick Start'
    PLAN_WITH_AI = 'Plan with AI'
    PLAN_TYPE_CHOICES = [
        (PLAN_QUICK_START, 'Quick Start'),
        (PLAN_WITH_AI, 'Plan with AI'),
    ]

    guest = models.ForeignKey(Guest, on_delete=models.CASCADE, related_name='itineraries')
    plan_type = models.CharField(max_length=20, choices=PLAN_TYPE_CHOICES)

    quick_start_tag = models.CharField(max_length=50, blank=True, null=True)

    number_of_pax = models.PositiveIntegerField(blank=True, null=True)
    start_date = models.DateField(blank=True, null=True)
    end_date = models.DateField(blank=True, null=True)
    preferred_cuisine = models.CharField(max_length=100, blank=True, null=True)
    price_range = models.CharField(max_length=10, blank=True, null=True)

    itinerary_data = models.JSONField(blank=True, null=True)
    email_sent = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'{self.plan_type} for {self.guest.display_name}'