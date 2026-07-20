from datetime import date

from django import forms

from .models import DietaryTag, Vendor
from .utils import MAX_ITINERARY_DAYS, booking_date_range


TRAVELLER_LANGUAGE_CHOICES = [
    ('English', 'English'),
    ('Chinese', 'Chinese (Mandarin)'),
    ('Malay', 'Malay'),
    ('Tamil', 'Tamil'),
    ('Japanese', 'Japanese'),
    ('Korean', 'Korean'),
]

VENDOR_LANGUAGE_CHOICES = [
    ('English', 'English'),
    ('Chinese', 'Chinese (Mandarin)'),
    ('Malay', 'Malay'),
    ('Tamil', 'Tamil'),
]

DIETARY_CHOICES = [
    ('halal', 'Halal certified'),
    ('vegetarian', 'Vegetarian'),
    ('vegan', 'Vegan'),
    ('gluten-free', 'Gluten-free'),
    ('seafood', 'Seafood-friendly'),
    ('healthier choice', 'Healthier choice'),
    ('lactose free', 'Lactose free'),
]

CUISINE_CHOICES = [
    ('', 'Any cuisine'),
    ('Chinese', 'Chinese'),
    ('Malay', 'Malay'),
    ('Indian', 'Indian'),
    ('Peranakan', 'Peranakan'),
    ('Western', 'Western'),
    ('Seafood', 'Seafood'),
    ('Desserts', 'Desserts'),
]


class BookingForm(forms.Form):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        min_date, max_date = booking_date_range()
        self.fields['booking_date'].widget.attrs['min'] = min_date.isoformat()
        self.fields['booking_date'].widget.attrs['max'] = max_date.isoformat()

    def clean_booking_date(self):
        booking_date = self.cleaned_data['booking_date']
        min_date, max_date = booking_date_range()
        if booking_date < min_date or booking_date > max_date:
            raise forms.ValidationError('Choose a date from today up to one year ahead.')
        return booking_date

    display_name = forms.CharField(
        label='Full name',
        max_length=150,
        widget=forms.TextInput(attrs={'class': 'tl-input app-input', 'placeholder': 'Your full name'}),
    )
    email = forms.EmailField(
        widget=forms.EmailInput(attrs={'class': 'tl-input app-input', 'placeholder': 'you@email.com'}),
    )
    country = forms.CharField(
        max_length=100,
        widget=forms.TextInput(attrs={'class': 'tl-input app-input', 'placeholder': 'e.g. Australia'}),
    )
    your_language = forms.ChoiceField(
        label='Your language',
        choices=TRAVELLER_LANGUAGE_CHOICES,
        initial='English',
        help_text='Vendor replies will be shown in this language.',
        widget=forms.Select(attrs={'class': 'tl-input app-select'}),
    )
    pax = forms.IntegerField(
        min_value=1, max_value=20, initial=2,
        widget=forms.NumberInput(attrs={'class': 'tl-input app-input', 'min': 1, 'max': 20}),
    )
    booking_date = forms.DateField(
        widget=forms.DateInput(attrs={'class': 'tl-input app-input', 'type': 'date'}),
    )
    booking_time = forms.TimeField(
        widget=forms.TimeInput(attrs={'class': 'tl-input app-input', 'type': 'time'}),
    )
    special_request = forms.CharField(
        required=False,
        label='Special requests',
        widget=forms.Textarea(attrs={
            'class': 'tl-input app-input', 'rows': 3,
            'placeholder': 'Write in any language — allergies, seating, dietary needs, etc.',
        }),
    )


class ItineraryAIForm(forms.Form):
    pax = forms.IntegerField(
        min_value=1, max_value=20, initial=2,
        widget=forms.NumberInput(attrs={'class': 'tl-input app-input'}),
    )
    dietary = forms.MultipleChoiceField(
        choices=DIETARY_CHOICES, required=False,
        widget=forms.CheckboxSelectMultiple,
    )
    start_date = forms.DateField(widget=forms.DateInput(attrs={'class': 'tl-input app-input', 'type': 'date'}))
    end_date = forms.DateField(widget=forms.DateInput(attrs={'class': 'tl-input app-input', 'type': 'date'}))
    cuisine = forms.ChoiceField(
        choices=CUISINE_CHOICES, required=False,
        widget=forms.Select(attrs={'class': 'tl-input app-select'}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        today = date.today()
        for field_name in ('start_date', 'end_date'):
            self.fields[field_name].widget.attrs['min'] = today.isoformat()

    def clean(self):
        cleaned_data = super().clean()
        start = cleaned_data.get('start_date')
        end = cleaned_data.get('end_date')
        if start and end:
            if end < start:
                raise forms.ValidationError('End date must be on or after start date.')
            day_count = (end - start).days + 1
            if day_count > MAX_ITINERARY_DAYS:
                raise forms.ValidationError(
                    f'For this prototype, itineraries are limited to {MAX_ITINERARY_DAYS} days.',
                )
        return cleaned_data


class ItineraryEmailForm(forms.Form):
    name = forms.CharField(
        max_length=150,
        widget=forms.TextInput(attrs={'class': 'tl-input app-input', 'placeholder': 'Your name'}),
    )
    email = forms.EmailField(
        widget=forms.EmailInput(attrs={'class': 'tl-input app-input', 'placeholder': 'Email address'}),
    )


class ReviewForm(forms.Form):
    rating = forms.ChoiceField(
        choices=[(i, f'{i} ★') for i in range(5, 0, -1)],
        widget=forms.RadioSelect,
        label='Your rating',
    )
    comment = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={
            'class': 'tl-input app-input', 'rows': 4,
            'placeholder': 'Share your experience…',
        }),
    )


class VendorResponseForm(forms.Form):
    action = forms.ChoiceField(choices=[('accept', 'Accept'), ('decline', 'Decline')])
    vendor_note = forms.CharField(
        required=False,
        label='Your reply',
        widget=forms.Textarea(attrs={
            'rows': 2,
            'class': 'tl-input app-input',
            'placeholder': 'Reply in your preferred language — traveller sees a translation',
        }),
    )


class VendorProfileForm(forms.ModelForm):
    preferred_language = forms.ChoiceField(
        choices=VENDOR_LANGUAGE_CHOICES,
        label='Preferred language',
        widget=forms.Select(attrs={'class': 'tl-input app-select'}),
    )
    dietary = forms.MultipleChoiceField(
        choices=DIETARY_CHOICES,
        required=False,
        label='Dietary specifications',
    )

    class Meta:
        model = Vendor
        fields = [
            'name', 'tagline', 'description', 'address', 'opening_hours',
            'preferred_language', 'image',
        ]
        widgets = {
            'name': forms.TextInput(attrs={'class': 'tl-input app-input', 'placeholder': 'Stall name'}),
            'tagline': forms.TextInput(attrs={'class': 'tl-input app-input', 'placeholder': 'Short tagline'}),
            'description': forms.Textarea(attrs={'class': 'tl-input app-input', 'rows': 4}),
            'address': forms.TextInput(attrs={'class': 'tl-input app-input', 'placeholder': 'Full address'}),
            'opening_hours': forms.Textarea(attrs={'class': 'tl-input app-input', 'rows': 3}),
            'image': forms.FileInput(attrs={'class': 'tl-input app-input', 'accept': 'image/*'}),
        }
        labels = {
            'name': 'Stall name',
            'tagline': 'Short summary',
            'description': 'About your stall',
            'address': 'Address',
            'opening_hours': 'Opening hours',
            'image': 'Stall photo',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['image'].required = False
        if self.instance and self.instance.pk:
            self.fields['preferred_language'].initial = self.instance.preferred_language
        if self.instance and self.instance.pk:
            self.fields['dietary'].initial = self.instance.get_dietary_tags_list()

    def clean_image(self):
        image = self.cleaned_data.get('image')
        if image and image.size > 5 * 1024 * 1024:
            raise forms.ValidationError('Image must be 5 MB or smaller.')
        return image

    def save(self, commit=True):
        vendor = super().save(commit=commit)
        if commit:
            tag_objects = []
            for name in self.cleaned_data.get('dietary', []):
                tag, _ = DietaryTag.objects.get_or_create(name=name)
                tag_objects.append(tag)
            vendor.dietary_tags.set(tag_objects)
        return vendor