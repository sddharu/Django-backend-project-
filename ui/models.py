from time import time
from django.db import models
from django.utils import timezone
from datetime import timedelta
from django.contrib.auth.hashers import make_password, check_password
from django.db import models,transaction
from twilio.rest import Client
from django.conf import settings
from django.contrib.auth.models import AbstractBaseUser
import uuid
from django.db.models import Max
import re
from django.core.exceptions import ValidationError
from django.db.models.signals import post_migrate
from django.dispatch import receiver

DONOR_TYPE_CHOICES = [
    ("Individual", "Individual"),
    ("Corporate", "Corporate"),
    ("Association", "Association"),
]

DONATION_FREQUENCY_CHOICES = [
    ("One-time", "One-time"),
    ("Monthly", "Monthly"),
    ("Quarterly", "Quarterly"),
    ("Yearly", "Yearly"),
]

GENDER_CHOICES = [
    ("Male", "Male"),
    ("Female", "Female"),
    ("Other", "Other"),
]

class User(models.Model):
    ROLE_CHOICES = [
        ("donor", "Donor"),
        ("charity", "Charity"),
        ("campaign", "Campaign"),
    ]

    ROLE_MAP = {
        1: {
            "role": "donor",
            "title": "I want to Donate",
            "subtitle": "Support causes you care about, or start a fundraiser for someone in need."
        },
        2: {
            "role": "charity",
            "title": "We are a Charity",
            "subtitle": "Register your NGO, trust, or charity to receive donations and grow your impact."
        },
        3: {
            "role": "campaign",
            "title": "Start a Campaign",
            "subtitle": "Create a campaign for yourself or someone in need — medical, food, blood, or education support."
        }
    }

    mobile = models.CharField(max_length=15)
    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        blank=True,
        null=True
    )

    # Admin flags
    is_staff = models.BooleanField(default=False)
    is_superuser = models.BooleanField(default=False)
    is_verified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    
    # Password
    password = models.CharField(max_length=128, null=True, blank=True)
    is_active = models.BooleanField(default=True)
    is_deleted = models.BooleanField(default=False)
    deleted_at = models.DateTimeField(null=True, blank=True)
    last_password_updated_on = models.DateTimeField(null=True, blank=True)

    # Forget password
    password_last_changed_at = models.DateTimeField(null=True, blank=True)
    password_change_method = models.CharField(max_length=30, null=True, blank=True)

    # Onboarding
    onboarding_step = models.CharField(max_length=30, default="role")

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['mobile'],
                condition=models.Q(is_deleted=False),
                name='unique_mobile_active_user'
            )
        ]

    def set_password(self, raw_password):
        self.password = make_password(raw_password)

    def check_password(self, raw_password):
        if not self.password:
            return False
        return check_password(raw_password, self.password)

    def __str__(self):
        return self.mobile

    # ✅ Helper method to get role details from ROLE_MAP
    @classmethod
    def get_role_details(cls, role_id):
        """
        Returns a dictionary with role, title, and subtitle from ROLE_MAP
        """
        return cls.ROLE_MAP.get(role_id)

# class User(models.Model):
#     ROLE_CHOICES = [
#         ("donor", "Donor"),
#         ("charity", "Charity"),
#     ]

#     mobile = models.CharField(max_length=15)
#     role = models.CharField(
#         max_length=20,
#         choices=ROLE_CHOICES,
#         blank=True,
#         null=True
#     )
#     # Admin flags (optional — use is_staff/is_superuser to identify admin users)
#     is_staff = models.BooleanField(default=False)
#     is_superuser = models.BooleanField(default=False)
#     is_verified = models.BooleanField(default=False)
#     created_at = models.DateTimeField(auto_now_add=True)
    
#     # Password field for login
#     password = models.CharField(max_length=128, null=True, blank=True)
#     is_active = models.BooleanField(default=True)
#     is_deleted = models.BooleanField(default=False)
#     deleted_at = models.DateTimeField(null=True, blank=True)
#     last_password_updated_on = models.DateTimeField(null=True, blank=True)

#     #forgetpassword
#     password_last_changed_at = models.DateTimeField(null=True, blank=True)
#     password_change_method = models.CharField(max_length=30, null=True, blank=True)

#     # Onboarding step tracking
#     onboarding_step = models.CharField(
#         max_length=30,
#         default="role"
#     )

#     class Meta:
#         # Allow multiple users with same mobile if old one is deleted
#         constraints = [
#             models.UniqueConstraint(
#                 fields=['mobile'],
#                 condition=models.Q(is_deleted=False),
#                 name='unique_mobile_active_user'
#             )
#         ]
    
#     def set_password(self, raw_password):
#         """Set password using Django's password hashing"""
#         self.password = make_password(raw_password)

#     def check_password(self, raw_password):
#         """Check if the provided password matches the stored password"""
#         if not self.password:
#             return False
#         return check_password(raw_password, self.password)

#     def __str__(self):
#         return self.mobile  """

class AuditTrail(models.Model):
    PERFORMED_BY = (
        ("USER", "User"),
        ("ADMIN", "Admin"),
        ("SYSTEM", "System"),
    )

    user = models.ForeignKey(User, on_delete=models.CASCADE)
    action = models.CharField(max_length=255)
    performed_by = models.CharField(max_length=10, choices=PERFORMED_BY)
    timestamp = models.DateTimeField(auto_now_add=True) 

class OTP(models.Model):

    FLOW_CHOICES = [
        ("signup", "Signup"),
        ("signin", "Signin"),
        ("forgot", "Forgot Password"),
        ("update", "Update Password"),
    ]

    OTP_RESPONSE_MAP = {
        "signup": {"title": "Signup OTP", "message": "OTP sent for signup"},
        "signin": {"title": "Signin OTP", "message": "OTP sent for signin"},
        "forgot_password": {"title": "Forgot Password OTP", "message": "OTP sent for password reset"},
        "update_password": {"title": "Update Password OTP", "message": "OTP sent for password update"},
    }

    mobile = models.CharField(max_length=15)
    otp = models.CharField(max_length=6)

    type = models.CharField(
        max_length=10,
        choices=FLOW_CHOICES,
        null=True,
        blank=True
    )
    title = models.CharField(max_length=100,choices=OTP_RESPONSE_MAP.values(),
        null=True,
        blank=True)            # e.g., "Signup OTP"
    message = models.CharField(max_length=255,choices=OTP_RESPONSE_MAP.values(),
        null=True,
        blank=True)

    verified_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField()
    is_used = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def is_expired(self):
        return timezone.now() > self.expires_at
    
    @classmethod
    def get_otp_response(cls, otp_type):
        """
        Returns a dictionary: {"title": ..., "message": ...} for a given OTP type
        """
        return cls.OTP_RESPONSE_MAP.get(otp_type, {"title": "", "message": ""})

    def __str__(self):
        return f"{self.mobile} - {self.type}"




class DonorProfile(models.Model):
    donor_id = models.CharField(
    max_length=10,
    unique=False,
    editable=False,
    null=True,     # ✅ ALLOW NULL
    blank=True
)

    CATEGORY_CHOICES = [
        ("NGO", "NGO"),
        ("Trust", "Trust"),
        ("Society", "Society"),
    ]
    user = models.ForeignKey(User, on_delete=models.CASCADE)

    
    first_name = models.CharField(max_length=100)
    email = models.EmailField()
    categories = models.JSONField(default=list, blank=True)
    pincode = models.CharField(max_length=10)
    pan = models.CharField(max_length=10, blank=True, null=True)

    profile_pic = models.ImageField(upload_to="donor/profile/", null=True, blank=True)


   

    DONOR_TYPE_CHOICES = [
        ("individual", "Individual"),
        ("corporate", "Corporate"),
        ("association", "Association"),
    ]

    DONATION_FREQUENCY_CHOICES = [
        ("one_time", "One-time"),
        ("monthly", "Monthly"),
        ("quarterly", "Quarterly"),
        ("yearly", "Yearly"),
    ]

    donor_type = models.CharField(
        max_length=20,
        choices=DONOR_TYPE_CHOICES
    )

    donation_frequency = models.CharField(
        max_length=20,
        choices=DONATION_FREQUENCY_CHOICES,
        null=True,
        blank=True
    )

    # @property
    # def is_editable(self):
    #     return self.status == "active"

    # registered_on = models.DateTimeField(default=timezone.now)
    # updated_on = models.DateTimeField(auto_now=True)

    GENDER_CHOICES = [
        ("male", "Male"),
        ("female", "Female"),
        ("other", "Other"),
    ]
    gender = models.CharField(
        max_length=10, choices=GENDER_CHOICES, null=True, blank=True
    )

    dob = models.DateField(null=True, blank=True)
    alternate_mobile = models.CharField(max_length=15, null=True, blank=True)

    ADDRESS_TYPE_CHOICES = [
        ("home", "Home"),
        ("work", "Work"),
        ("office", "Office"),
    ]
    # address_type = models.CharField(
    #     max_length=10, choices=ADDRESS_TYPE_CHOICES, null=True, blank=True
    # )
    address = models.TextField(null=True, blank=True)

    social_links = models.JSONField(null=True, blank=True)
    aadhar = models.CharField(max_length=12, null=True, blank=True)

    
    ACCOUNT_TYPE_CHOICES = [
        ("partial", "Partial"),
        ("full", "Full"),
    ]

    ACCOUNT_STATUS_CHOICES = [
        ("verified", "Verified"),
        ("not_verified", "Not Verified"),
    ]

    STATUS_CHOICES = [
        ("active", "Active"),
        ("inactive", "Inactive"),
    ]

    account_type = models.CharField(
        max_length=10,
        choices=ACCOUNT_TYPE_CHOICES,
        default="partial"
    )

    account_status = models.CharField(
        max_length=15,
        choices=ACCOUNT_STATUS_CHOICES,
        default="not_verified"
    )

    status = models.CharField(
        max_length=10,
        choices=STATUS_CHOICES,
        default="active"
    )
    delete_requested = models.BooleanField(default=False)
    delete_requested_at = models.DateTimeField(null=True, blank=True)
    delete_reason = models.TextField(null=True, blank=True)


    is_delete_requested = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)
    registered_on = models.DateTimeField(default=timezone.now)
    updated_on = models.DateTimeField(auto_now=True)

    is_verified = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    is_editable = models.BooleanField(default=False)

    def save(self, *args, **kwargs):
        if not self.donor_id:
            with transaction.atomic():
                # Consider all existing donor_id values (active and inactive)
                numeric_ids = DonorProfile.objects.filter(
                    donor_id__regex=r'^DNL-(\d+)$'
                ).values_list('donor_id', flat=True)

                if numeric_ids:
                    max_num = max(int(d.split('-')[1]) for d in numeric_ids if d)
                    next_num = max_num + 1
                else:
                    next_num = 1

                self.donor_id = f"DNL-{next_num:03d}"

        super().save(*args, **kwargs)
        
    
    def __str__(self):
        return self.donor_id




class AccountDeleteRequest(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)

    reason = models.TextField()
    status = models.CharField(
        max_length=20,
        choices=[
            ("PENDING", "Pending"),
            ("APPROVED", "Approved"),
            ("REJECTED", "Rejected"),
        ],
        default="PENDING"
    )

    requested_at = models.DateTimeField(auto_now_add=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    rejected_at = models.DateTimeField(null=True, blank=True)
    reject_reason = models.TextField(null=True, blank=True)

    def __str__(self):
        return f"{self.user.username} - {self.status}"
    

class PasswordOTP(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    medium = models.CharField(max_length=10)  # mobile / email
    otp = models.CharField(max_length=6)
    expires_at = models.DateTimeField()
    is_used = models.BooleanField(default=False)
    attempts = models.IntegerField(default=0)

    def __str__(self):
        return f"{self.user.mobile} - {self.otp}"
    

#forgetpassword
class PasswordResetOTP(models.Model):
    user = models.ForeignKey("User", on_delete=models.CASCADE)
    otp_hash = models.CharField(max_length=255)
    expires_at = models.DateTimeField()
    attempts = models.IntegerField(default=0)
    verified_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    

  

# =========================
# CHARITY
# =========================
class CharityProfile(models.Model):
    CATEGORY_CHOICES = [
        ("NGO", "NGO"),
        ("Trust", "Trust"),
        ("Society", "Society"),
    ]

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="charity_profile"
    )

    charity_id = models.CharField(
        max_length=10,
        unique=True,
        null=True,
        blank=True,
        editable=False
    )

    contact_name = models.CharField(
        max_length=50,
        null=True,
        blank=True
    )

    designation = models.CharField(
        max_length=30,
        null=True,
        blank=True
    )

    email = models.EmailField(
        null=True,
        blank=True
    )

    mobile = models.CharField(
        max_length=10,
        null=True,
        blank=True
    )

    gender = models.CharField(
        max_length=10,
        choices=[("Male", "Male"), ("Female", "Female"), ("Others", "Others")],
        null=True,
        blank=True
    )

    dob = models.DateField(
        null=True,
        blank=True
    )

    organization_name = models.CharField(
        max_length=200,
        null=True,
        blank=True
    )

    alternate_mobile = models.CharField(
        max_length=10,
        null=True,
        blank=True
    )
   

    social_media_link = models.URLField(
        null=True,
        blank=True
    )

    category = models.CharField(
        max_length=50,
        choices=CATEGORY_CHOICES,
        null=True,
        blank=True
    )

    is_verified = models.BooleanField(default=False)

    profile_status = models.CharField(
        max_length=30,
        default="Active"  # Active / Under Verification / Deletion Requested
    )

    is_active = models.BooleanField(default=True)
    is_approved = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    last_updated_on = models.DateTimeField(auto_now=True)
    last_verified_on = models.DateTimeField(null=True, blank=True)

    is_deleted = models.BooleanField(default=False)

    def __str__(self):
        return self.organization_name or "Charity Profile"





class CharityAddress(models.Model):
    charity = models.ForeignKey(CharityProfile, on_delete=models.CASCADE,related_name="addresses")
    address_type = models.CharField(
        max_length=10,
        choices=[("Home", "Home"), ("Work", "Work"), ("Office", "Office")]
    )
    address = models.TextField(null=True, blank=True)
    city = models.CharField(max_length=50, null=True, blank=True)
    state = models.CharField(max_length=50, null=True, blank=True)
    pincode = models.CharField(max_length=6, null=True, blank=True)

    is_active = models.BooleanField(default=True)
    created_on = models.DateTimeField(default=timezone.now)


class CharityPreference(models.Model):
    charity = models.OneToOneField(
        CharityProfile,
        on_delete=models.CASCADE,
        related_name="preferences"
    )

    donation_interests = models.JSONField(default=list, blank=True)
    created_on = models.DateTimeField(default=timezone.now)


    
class ActivityLog(models.Model):
    charity = models.ForeignKey(
        CharityProfile, on_delete=models.CASCADE, null=True, blank=True
    )
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    action = models.CharField(max_length=100, default="")
    old_value = models.TextField(blank=True, default="")
    new_value = models.TextField(blank=True, default="")
    created_on = models.DateTimeField(default=timezone.now)

class ProfileHistory(models.Model):
    charity = models.ForeignKey(CharityProfile, on_delete=models.CASCADE)
    field_name = models.CharField(max_length=50)
    old_value = models.TextField()
    new_value = models.TextField()
    changed_on = models.DateTimeField(default=timezone.now)

    
class AccountDeleteRequest2(models.Model):
    charity = models.ForeignKey(
        CharityProfile,
        on_delete=models.CASCADE,
        related_name="delete_requests"
    )
    requested_on = models.DateTimeField(default=timezone.now)

    approved = models.BooleanField(
        null=True,
        default=None
    )  # None = PENDING, True = APPROVED, False = REJECTED

    approved_on = models.DateTimeField(null=True, blank=True)
    reject_reason = models.TextField(null=True, blank=True)
    
    is_cancelled = models.BooleanField(default=False)  # Track if cancelled by charity
    cancelled_on = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"Delete request - {self.charity.charity_id}"
 


class PasswordOTP2(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    otp_code = models.CharField(max_length=4)
    medium = models.CharField(max_length=10)  # 'mobile' or 'email'
    expiry_time = models.DateTimeField()
    attempts = models.IntegerField(default=0)
    resend_count = models.IntegerField(default=0)
    status = models.CharField(max_length=10, choices=[("PENDING","Pending"), ("USED","Used"), ("EXPIRED","Expired")], default="PENDING")
    created_at = models.DateTimeField(auto_now_add=True)

class PasswordHistory2(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    password_hash = models.CharField(max_length=128)
    created_at = models.DateTimeField(auto_now_add=True)

class PasswordLock2(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    locked_at = models.DateTimeField()
    unlock_at = models.DateTimeField()







#charityblogs
class CharityBlogCategoryType(models.Model):
    category_type_name = models.CharField(
        max_length=50
    )

    category_type_code = models.CharField(
        max_length=20,
        unique=True
    )

    description = models.TextField(
        max_length=200,
        blank=True,
        null=True
    )

    status = models.BooleanField(
        default=True
    )  # True = Active, False = Inactive

    display_order = models.PositiveIntegerField(
        blank=True,
        null=True
    )

    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        related_name="charity_created_blog_category_types"
    )

    created_date = models.DateTimeField(default=timezone.now)

    last_updated_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="charity_updated_blog_category_types"
    )

    last_updated_date = models.DateTimeField(
        auto_now=True
    )

    class Meta:
        ordering = ["display_order", "category_type_name"]
        verbose_name = "Blog Category Type"
        verbose_name_plural = "Blog Category Types"

    def __str__(self):
        return self.category_type_name

    def clean(self):
        # Category Type Name: Alphabetic only, 2–50 chars
        if not re.match(r"^[A-Za-z ]{2,50}$", self.category_type_name):
            raise ValidationError({
                "category_type_name": "Please enter a valid category type"
            })

        # Category Type Code: Uppercase alphanumeric only
        if not re.match(r"^[A-Z0-9]+$", self.category_type_code):
            raise ValidationError({
                "category_type_code": "Category type code must be uppercase alphanumeric"
            })

        # Display Order: Positive integer
        if self.display_order is not None and self.display_order <= 0:
            raise ValidationError({
                "display_order": "Invalid display order"
            })




class CharityBlogType(models.Model):
    blog_type_name = models.CharField(
        max_length=60
    )

    blog_type_code = models.CharField(
        max_length=20,
        unique=True
    )

    description = models.TextField(
        max_length=250,
        blank=True,
        null=True
    )

    # Visible To (Multi-select logic)
    visible_to_donor = models.BooleanField(default=False)
    visible_to_charity = models.BooleanField(default=False)

    show_as_filter = models.BooleanField(default=True)

    status = models.BooleanField(
        default=True
    )  # True = Active, False = Inactive

    display_order = models.PositiveIntegerField(
        blank=True,
        null=True
    )

    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        related_name="charity_created_blog_types"
    )

    created_date = models.DateTimeField(default=timezone.now)


    last_updated_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="charity_updated_blog_types"
    )

    last_updated_date = models.DateTimeField(
        auto_now=True
    )

    class Meta:
        ordering = ["display_order", "blog_type_name"]
        verbose_name = "Blog Type"
        verbose_name_plural = "Blog Types"

    def __str__(self):
        return self.blog_type_name

    def clean(self):
        # Blog Type Name: Min 3, Max 60
        if not (3 <= len(self.blog_type_name) <= 60):
            raise ValidationError({
                "blog_type_name": "Please enter a valid blog type"
            })

        # Blog Type Code: Uppercase alphanumeric
        if not re.match(r"^[A-Z0-9]+$", self.blog_type_code):
            raise ValidationError({
                "blog_type_code": "Blog type code must be uppercase alphanumeric"
            })

        # Visible To: At least one must be selected
        if not self.visible_to_donor and not self.visible_to_charity:
            raise ValidationError({
                "visible_to_donor": "Please select visibility",
                "visible_to_charity": "Please select visibility"
            })

        # Display Order: Positive integer
        if self.display_order is not None and self.display_order <= 0:
            raise ValidationError({
                "display_order": "Invalid display order"
            })

# --------------------------
# Auto-create default values after migrations (no superuser needed)
# --------------------------
@receiver(post_migrate)
def charity_default_blog_master_data(sender, **kwargs):
    if sender.name != "ui":
        return

    # Try to get superuser, if none exists, use None
    admin_user = User.objects.filter(is_superuser=True).first() or None

    # ---- Blog Category Types ----
    categories = [
        ("NGO", "NGO"),
        ("Trust", "TRUST"),
        ("Society", "SOCIETY"),
        ("Foundation", "FOUNDATION"),
        ("Non-Profit Organization", "NONPROFIT"),
        ("CSR / Corporate Partner", "CSR"),
        ("Hospital / Medical Institution", "HOSPITAL"),
        ("Blood Bank", "BLOODBANK"),
        ("Educational Institution", "EDUCATION"),
        ("Government / Public Body", "GOVERNMENT"),
    ]
    for i, (name, code) in enumerate(categories, start=1):
        CharityBlogCategoryType.objects.get_or_create(
            category_type_code=code,
            defaults={
                "category_type_name": name,
                "status": True,
                "display_order": i,
                "created_by": admin_user,
                "created_date": timezone.now()
            }
        )

    # ---- Blog Types ----
    blog_types = [
        ("Events & Drives", "EVENTS"),
        ("Charity Updates", "UPDATES"),
        ("Impact Stories", "IMPACT"),
        ("Partnerships", "PARTNERS"),
        ("Announcements", "ANNOUNCE"),
        ("Platform Updates", "PLATFORM"),
        ("Emergency Updates", "EMERGENCY"),
        ("Success Stories", "SUCCESS"),
    ]
    for i, (name, code) in enumerate(blog_types, start=1):
        CharityBlogType.objects.get_or_create(
            blog_type_code=code,
            defaults={
                "blog_type_name": name,
                "visible_to_donor": True,
                "visible_to_charity": True,
                "status": True,
                "display_order": i,
                "created_by": admin_user,
                "created_date": timezone.now()
            }
        )




class CharityBlog(models.Model):

    STATUS_CHOICES = (
        ("DRAFT", "Draft"),
        ("PUBLISHED", "Published"),
        ("ARCHIVED", "Archived"),
    )

    PROFILE_TYPE_CHOICES = (
        ("DONOR", "Donor"),
        ("CHARITY", "Charity"),
        ("BOTH", "Both"),
    )

    title = models.CharField(max_length=120)
    short_description = models.TextField(max_length=180)
    main_content = models.TextField()  # ✅ exact name
    # donor_profile = models.ForeignKey('DonorProfile', on_delete=models.SET_NULL, null=True, blank=True, related_name='blogs')
    # charity_profile = models.ForeignKey('CharityProfile', on_delete=models.SET_NULL, null=True, blank=True, related_name='blogs')
    category_type = models.ForeignKey(CharityBlogCategoryType, on_delete=models.PROTECT)
    blog_type = models.ForeignKey(CharityBlogType, on_delete=models.PROTECT)
    profile_type = models.CharField(max_length=10, choices=PROFILE_TYPE_CHOICES)
    cover_image = models.ImageField(upload_to="blogs/covers/")
    video_file = models.FileField(upload_to="blogs/videos/", null=True, blank=True)
    video_url = models.URLField(null=True, blank=True)
    pdf_attachment = models.FileField(upload_to="blogs/pdfs/", null=True, blank=True)
    publish_status = models.CharField(max_length=10, choices=STATUS_CHOICES)
    publish_date = models.DateTimeField(null=True, blank=True)
    schedule_publish = models.BooleanField(default=False)
    featured_blog = models.BooleanField(default=False)
    status_change_reason = models.TextField(null=True, blank=True)
    author = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    view_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.title
    


class CharityBlogAdditionalImage(models.Model):
    blog = models.ForeignKey(
        CharityBlog,
        on_delete=models.CASCADE,
        related_name="additional_images"
    )
    additional_image = models.ImageField(upload_to="blogs/additional/")



class CharityBlogLike(models.Model):
    blog = models.ForeignKey(
        CharityBlog,
        on_delete=models.CASCADE,
        related_name="likes"
    )
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="charity_blog_likes",
        null=True,  
        blank=True  
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("blog", "user")


class CharityBlogReport(models.Model):

    REASON_CHOICES = (
        ("INAPPROPRIATE", "Inappropriate Content"),
        ("MISLEADING", "Misleading Information"),
        ("SPAM", "Spam"),
        ("OTHER", "Other"),
    )

    blog = models.ForeignKey(
        CharityBlog,
        on_delete=models.CASCADE,
        related_name="reports"
    )

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="charity_blog_reports",
        null=True,  
        blank=True  
    )

    report_reason = models.CharField(max_length=30, choices=REASON_CHOICES)
    other_reason = models.CharField(max_length=255, null=True, blank=True)
    additional_notes = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("blog", "user")


class CharityBlogShare(models.Model):
    blog = models.ForeignKey(CharityBlog, on_delete=models.CASCADE)
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("blog", "user")








#donorBlogs
class DonorBlogCategoryType(models.Model):
    category_type_name = models.CharField(
        max_length=50
    )

    category_type_code = models.CharField(
        max_length=20,
        unique=True
    )

    description = models.TextField(
        max_length=200,
        blank=True,
        null=True
    )

    status = models.BooleanField(
        default=True
    )  # True = Active, False = Inactive

    display_order = models.PositiveIntegerField(
        blank=True,
        null=True
    )

    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        related_name="donor_created_blog_category_types"
    )

    created_date = models.DateTimeField(default=timezone.now)

    last_updated_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="donor_updated_blog_category_types"
    )

    last_updated_date = models.DateTimeField(
        auto_now=True
    )

    class Meta:
        ordering = ["display_order", "category_type_name"]
        verbose_name = "Blog Category Type"
        verbose_name_plural = "Blog Category Types"

    def __str__(self):
        return self.category_type_name

    def clean(self):
        # Category Type Name: Alphabetic only, 2–50 chars
        if not re.match(r"^[A-Za-z ]{2,50}$", self.category_type_name):
            raise ValidationError({
                "category_type_name": "Please enter a valid category type"
            })

        # Category Type Code: Uppercase alphanumeric only
        if not re.match(r"^[A-Z0-9]+$", self.category_type_code):
            raise ValidationError({
                "category_type_code": "Category type code must be uppercase alphanumeric"
            })

        # Display Order: Positive integer
        if self.display_order is not None and self.display_order <= 0:
            raise ValidationError({
                "display_order": "Invalid display order"
            })




class DonorBlogType(models.Model):
    blog_type_name = models.CharField(
        max_length=60
    )

    blog_type_code = models.CharField(
        max_length=20,
        unique=True
    )

    description = models.TextField(
        max_length=250,
        blank=True,
        null=True
    )

    # Visible To (Multi-select logic)
    visible_to_donor = models.BooleanField(default=False)
    visible_to_charity = models.BooleanField(default=False)

    show_as_filter = models.BooleanField(default=True)

    status = models.BooleanField(
        default=True
    )  # True = Active, False = Inactive

    display_order = models.PositiveIntegerField(
        blank=True,
        null=True
    )

    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        related_name="donor_created_blog_types"
    )

    created_date = models.DateTimeField(default=timezone.now)


    last_updated_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="donor_updated_blog_types"
    )

    last_updated_date = models.DateTimeField(
        auto_now=True
    )

    class Meta:
        ordering = ["display_order", "blog_type_name"]
        verbose_name = "Blog Type"
        verbose_name_plural = "Blog Types"

    def __str__(self):
        return self.blog_type_name

    def clean(self):
        # Blog Type Name: Min 3, Max 60
        if not (3 <= len(self.blog_type_name) <= 60):
            raise ValidationError({
                "blog_type_name": "Please enter a valid blog type"
            })

        # Blog Type Code: Uppercase alphanumeric
        if not re.match(r"^[A-Z0-9]+$", self.blog_type_code):
            raise ValidationError({
                "blog_type_code": "Blog type code must be uppercase alphanumeric"
            })

        # Visible To: At least one must be selected
        if not self.visible_to_donor and not self.visible_to_charity:
            raise ValidationError({
                "visible_to_donor": "Please select visibility",
                "visible_to_charity": "Please select visibility"
            })

        # Display Order: Positive integer
        if self.display_order is not None and self.display_order <= 0:
            raise ValidationError({
                "display_order": "Invalid display order"
            })

# --------------------------
# Auto-create default values after migrations (no superuser needed)
# --------------------------
@receiver(post_migrate)
def donor_default_blog_master_data(sender, **kwargs):
    # Ensure this runs for the current app so default master data is created
    if sender.name != "ui":
        return

    # Try to get superuser, if none exists, use None
    admin_user = User.objects.filter(is_superuser=True).first() or None

    # ---- Blog Category Types ----
    categories = [
        ("NGO", "NGO"),
        ("Trust", "TRUST"),
        ("Society", "SOCIETY"),
        ("Foundation", "FOUNDATION"),
        ("Non-Profit Organization", "NONPROFIT"),
        ("CSR / Corporate Partner", "CSR"),
        ("Hospital / Medical Institution", "HOSPITAL"),
        ("Blood Bank", "BLOODBANK"),
        ("Educational Institution", "EDUCATION"),
        ("Government / Public Body", "GOVERNMENT"),
    ]
    for i, (name, code) in enumerate(categories, start=1):
        DonorBlogCategoryType.objects.get_or_create(
            category_type_code=code,
            defaults={
                "category_type_name": name,
                "status": True,
                "display_order": i,
                "created_by": admin_user,
                "created_date": timezone.now()
            }
        )

    # ---- Blog Types ----
    blog_types = [
        ("Events & Drives", "EVENTS"),
        ("Charity Updates", "UPDATES"),
        ("Impact Stories", "IMPACT"),
        ("Partnerships", "PARTNERS"),
        ("Announcements", "ANNOUNCE"),
        ("Platform Updates", "PLATFORM"),
        ("Emergency Updates", "EMERGENCY"),
        ("Success Stories", "SUCCESS"),
    ]
    for i, (name, code) in enumerate(blog_types, start=1):
        DonorBlogType.objects.get_or_create(
            blog_type_code=code,
            defaults={
                "blog_type_name": name,
                "visible_to_donor": True,
                "visible_to_charity": True,
                "status": True,
                "display_order": i,
                "created_by": admin_user,
                "created_date": timezone.now()
            }
        )




class DonorBlog(models.Model):

    STATUS_CHOICES = (
        ("DRAFT", "Draft"),
        ("PUBLISHED", "Published"),
        ("ARCHIVED", "Archived"),
    )

    PROFILE_TYPE_CHOICES = (
        ("DONOR", "Donor"),
        ("CHARITY", "Charity"),
        ("BOTH", "Both"),
    )

    title = models.CharField(max_length=120)
    short_description = models.TextField(max_length=180)
    main_content = models.TextField()  # ✅ exact name
    # donor_profile = models.ForeignKey('DonorProfile', on_delete=models.SET_NULL, null=True, blank=True, related_name='blogs')
    # charity_profile = models.ForeignKey('CharityProfile', on_delete=models.SET_NULL, null=True, blank=True, related_name='blogs')
    category_type = models.ForeignKey(DonorBlogCategoryType, on_delete=models.PROTECT)
    blog_type = models.ForeignKey(DonorBlogType, on_delete=models.PROTECT)
    profile_type = models.CharField(max_length=10, choices=PROFILE_TYPE_CHOICES)
    cover_image = models.ImageField(upload_to="blogs/covers/")
    video_file = models.FileField(upload_to="blogs/videos/", null=True, blank=True)
    video_url = models.URLField(null=True, blank=True)
    pdf_attachment = models.FileField(upload_to="blogs/pdfs/", null=True, blank=True)
    publish_status = models.CharField(max_length=10, choices=STATUS_CHOICES)
    publish_date = models.DateTimeField(null=True, blank=True)
    schedule_publish = models.BooleanField(default=False)
    featured_blog = models.BooleanField(default=False)
    status_change_reason = models.TextField(null=True, blank=True)
    author = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    view_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.title
    


class DonorBlogAdditionalImage(models.Model):
    blog = models.ForeignKey(
        DonorBlog,
        on_delete=models.CASCADE,
        related_name="additional_images"
    )
    additional_image = models.ImageField(upload_to="blogs/additional/")



class DonorBlogLike(models.Model):
    blog = models.ForeignKey(
        DonorBlog,
        on_delete=models.CASCADE,
        related_name="likes"
    )
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="donor_blog_likes",
        null=True,  
        blank=True  
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("blog", "user")


class DonorBlogReport(models.Model):

    REASON_CHOICES = (
        ("INAPPROPRIATE", "Inappropriate Content"),
        ("MISLEADING", "Misleading Information"),
        ("SPAM", "Spam"),
        ("OTHER", "Other"),
    )

    blog = models.ForeignKey(
        DonorBlog,
        on_delete=models.CASCADE,
        related_name="reports"
    )

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="donor_blog_reports",
        null=True,  
        blank=True  
    )

    report_reason = models.CharField(max_length=30, choices=REASON_CHOICES)
    other_reason = models.CharField(max_length=255, null=True, blank=True)
    additional_notes = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("blog", "user")


class DonorBlogShare(models.Model):
    blog = models.ForeignKey(CharityBlog, on_delete=models.CASCADE)
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("blog", "user")








#donor-stories

class DonorStory(models.Model):

    STORY_STATUS = (
        ("Pending", "Pending"),
        ("Approved", "Approved"),
        ("Rejected", "Rejected"),
    )

    STORY_TYPE_CHOICES = (
        ("Impact", "Impact"),
        ("Experience", "Experience"),
        ("Update", "Update"),
    )

    DONATION_TYPE_CHOICES = (
        ("Money", "Money"),
        ("Food", "Food"),
        ("Clothes", "Clothes"),
        ("Blood", "Blood"),
        ("Others", "Others"),
    )

    story_id = models.AutoField(primary_key=True)

    story_title = models.CharField(max_length=100)
    full_description = models.TextField(max_length=2000)

    story_type = models.CharField(max_length=30, choices=STORY_TYPE_CHOICES)
    donation_type = models.CharField(max_length=30, choices=DONATION_TYPE_CHOICES)

    uploaded_image = models.ImageField(upload_to="stories/images/")
    media = models.FileField(upload_to="stories/media/", null=True, blank=True)

    submitted_by = models.CharField(
        max_length=20,
        choices=(("Donor", "Donor"), ("Charity", "Charity"), ("Lokarth", "Lokarth"))
    )

    author = models.ForeignKey(User, on_delete=models.CASCADE)

    status = models.CharField(
        max_length=20, choices=STORY_STATUS, default="Pending"
    )

    publish_this_story = models.BooleanField(default=False)

    # Track how many times the story has been viewed
    view_count = models.PositiveIntegerField(default=0)

    rejection_reason = models.TextField(null=True, blank=True)

    submitted_on = models.DateTimeField(auto_now_add=True)

    is_deleted = models.BooleanField(default=False)

    class Meta:
        ordering = ["-submitted_on"]




class DonorStoryLike(models.Model):
    story = models.ForeignKey(DonorStory, on_delete=models.CASCADE)
    user = models.ForeignKey(User, on_delete=models.CASCADE)

    class Meta:
        unique_together = ("story", "user")


class DonorStoryReport(models.Model):
    story = models.ForeignKey(DonorStory, on_delete=models.CASCADE)
    user = models.ForeignKey(User, on_delete=models.CASCADE)

    report_reason = models.CharField(max_length=100)
    description = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

class DonorStoryShare(models.Model):
    story = models.ForeignKey(
        DonorStory,
        on_delete=models.CASCADE,
        related_name="story_shares"
    )
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="user_story_shares"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("story", "user")





#CHarity-stories
class CharityStory(models.Model):

    STATUS_CHOICES = [
    ("PENDING", "Pending"),
    ("APPROVED", "Approved"),
    ("REJECTED", "Rejected"),
]


    STORY_TYPE_CHOICES = [
        ("impact", "Impact"),
        ("update", "Update"),
        ("experience", "Experience"),
    ]

    DONATION_TYPE_CHOICES = [
        ("money", "Money"),
        ("food", "Food"),
        ("clothes", "Clothes"),
        ("blood", "Blood"),
        ("others", "Others"),
    ]

    story_id = models.CharField(max_length=20, unique=True, editable=False)
    story_title = models.CharField(max_length=100)
    full_description = models.TextField(max_length=2000)

    story_type = models.CharField(max_length=20, choices=STORY_TYPE_CHOICES)
    donation_type = models.CharField(max_length=20, choices=DONATION_TYPE_CHOICES)

    uploaded_image = models.ImageField(upload_to="charity_stories/")
    author = models.ForeignKey(User, on_delete=models.CASCADE)
    # Optional display name for the story author (used when charity provides an author name)
    story_author_name = models.CharField(max_length=100, null=True, blank=True)

    submitted_by = models.CharField(default="Charity", max_length=20)

    status = models.CharField(
    max_length=20,
    choices=STATUS_CHOICES,
    default="PENDING"
    )


    rejection_reason = models.TextField(blank=True, null=True)
    approved_at = models.DateTimeField(null=True, blank=True)


    is_published = models.BooleanField(default=False)
    is_featured = models.BooleanField(default=False)

    view_count = models.PositiveIntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        if not self.story_id:
            # Generate sequential, human-friendly IDs like ch1, ch2, ...
            # Look for existing IDs that start with 'ch' and take the max numeric suffix
            existing_ids = self.__class__.objects.filter(story_id__startswith="ch").values_list('story_id', flat=True)
            max_n = 0
            for sid in existing_ids:
                try:
                    num = int(re.sub(r'^\D+', '', sid))
                    if num > max_n:
                        max_n = num
                except Exception:
                    continue
            self.story_id = f"ch{max_n + 1}"
        super().save(*args, **kwargs)



class CharityStoryLike(models.Model):
    story = models.ForeignKey(CharityStory, on_delete=models.CASCADE)
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("story", "user")


class CharityStoryReport(models.Model):
    story = models.ForeignKey(CharityStory, on_delete=models.CASCADE)
    user = models.ForeignKey(User, on_delete=models.CASCADE)

    report_reason = models.CharField(max_length=50)
    description = models.TextField()

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("story", "user")



class CharityStoryShare(models.Model):
    story = models.ForeignKey(CharityStory, on_delete=models.CASCADE)
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("story", "user")






#CRM/ADMIN Lokarth stories  

class LokarthStory(models.Model):

    # =====================
    # CHOICES
    # =====================
    STORY_TYPE_CHOICES = [
        ("IMPACT", "Impact"),
        ("UPDATE", "Update"),
        ("AWARENESS", "Awareness"),
    ]

    DONATION_TYPE_CHOICES = [
        ("FOOD", "Food"),
        ("MONEY", "Money"),
        ("CLOTHES", "Clothes"),
        ("EDUCATION", "Education"),
        ("MEDICAL", "Medical"),
    ]

    STATUS_CHOICES = [
        ("PENDING", "Pending"),
        ("APPROVED", "Approved"),
        ("REJECTED", "Rejected"),
    ]

    SUBMITTED_BY_CHOICES = [
        ("DONOR", "Donor"),
        ("CHARITY", "Charity"),
        ("LOKARTH", "Lokarth"),
    ]

    VISIBILITY_CHOICES = [
        ("PUBLIC", "Public"),
        ("HIDDEN", "Hidden"),
    ]

    # =====================
    # SYSTEM FIELDS
    # =====================
    story_id = models.CharField(
        max_length=20,
        unique=True,
        editable=False
    )

    # =====================
    # STORY CONTENT
    # =====================
    title = models.CharField(max_length=100)
    description = models.TextField(max_length=5000)

    story_type = models.CharField(
        max_length=20,
        choices=STORY_TYPE_CHOICES
    )

    donation_type = models.CharField(
        max_length=20,
        choices=DONATION_TYPE_CHOICES
    )

    # =====================
    # AUTHOR (MASKED)
    # =====================
    submitted_by = models.CharField(
        max_length=20,
        choices=SUBMITTED_BY_CHOICES
    )

    author_name = models.CharField(
        max_length=150
    )

    author_role = models.CharField(
        max_length=20
    )

    # =====================
    # STATUS & VISIBILITY
    # =====================
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="PENDING"
    )

    rejection_reason = models.TextField(
        null=True,
        blank=True
    )

    is_published = models.BooleanField(default=False)

    visibility = models.CharField(
        max_length=10,
        choices=VISIBILITY_CHOICES,
        default="PUBLIC"
    )

    # =====================
    # ADMIN CONTROLS
    # =====================
    is_featured = models.BooleanField(default=False)

    admin_notes = models.TextField(
        max_length=1000,
        null=True,
        blank=True
    )

    # =====================
    # MEDIA
    # =====================
    image = models.ImageField(
        upload_to="stories/images/",
        null=True,
        blank=True
    )

    media = models.FileField(
        upload_to="stories/media/",
        null=True,
        blank=True
    )

    # =====================
    # META
    # =====================
    submitted_at = models.DateTimeField(auto_now_add=True)
    published_at = models.DateTimeField(null=True, blank=True)

    is_deleted = models.BooleanField(default=False)

    # =====================
    # SAVE LOGIC
    # =====================
    def save(self, *args, **kwargs):
        if not self.story_id:
            last_id = LokarthStory.objects.aggregate(
                max_id=Max("story_id")
            )["max_id"]

            if last_id:
                last_number = int(last_id.replace("Lok", ""))
                self.story_id = f"Lok{last_number + 1}"
            else:
                self.story_id = "Lok1"

        super().save(*args, **kwargs)

    def __str__(self):
        return self.story_id


class LokarthStoryAuditLog(models.Model):

    ACTION_CHOICES = [
        ("CREATED", "Created"),
        ("APPROVED", "Approved"),
        ("REJECTED", "Rejected"),
        ("EDITED", "Edited"),
        ("DELETED", "Deleted"),
        ("FEATURED", "Marked Featured"),
        ("UNFEATURED", "Removed Featured"),
    ]

    story = models.ForeignKey(
        LokarthStory,
        on_delete=models.CASCADE,
        related_name="audit_logs"
    )

    admin = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )

    action = models.CharField(
        max_length=50,
        choices=ACTION_CHOICES
    )

    remarks = models.TextField(
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.story.story_id} - {self.action}"

