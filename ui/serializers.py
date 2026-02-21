import re
import json
from datetime import date
from rest_framework import serializers
from .models import DonorProfile
from .models import CharityBlog, CharityBlogLike, DonorBlog, DonorBlogLike


CATEGORY_CHOICES = [
                        "health",
                        "education",
                        "environment",
                        "Trust",
                        "animal_welfare",
                        "women_empowerment",
                    ]

class DonorProfileSerializer(serializers.ModelSerializer):
    # Expose donor_id directly in API responses (e.g. "DNL-001")
    donor_id = serializers.CharField(read_only=True)
    mobile = serializers.CharField(
        source="user.mobile",
        read_only=True
    )
    # -------------------------
    # FIELD VALIDATIONS
    # -------------------------

    first_name = serializers.CharField(required=True)
    def validate_first_name(self, value):
        value = value.strip()
        if not (3 <= len(value) <= 50):
            raise serializers.ValidationError(
                "Please enter a valid full name (3–50 characters)."
            )
        return value
    email = serializers.EmailField(required=False)
    
    def validate_email(self, value):
        regex = r"^[\w\.-]+@[\w\.-]+\.\w+$"
        if not re.match(regex, value):
            raise serializers.ValidationError(
                "Please enter a valid email address"
            )
        return value
    
    categories = serializers.ListField(
                    child=serializers.CharField(),
                    required=True
                )

    # Accept raw JSON or plain string for social_links; validator will normalize
    social_links = serializers.CharField(required=False, allow_null=True, allow_blank=True)

    def validate_categories(self, value):
        if not value:
            raise serializers.ValidationError(
                "Select at least one category."
            )

        invalid_categories = [category for category in value if category not in CATEGORY_CHOICES]

        if invalid_categories:
            raise serializers.ValidationError(
                f"Invalid category: {invalid_categories[0]}"
            )

        return value
    
    pan = serializers.CharField(required=False)
    def validate_pan(self, value):
        if not re.match(r"^[A-Z]{5}[0-9]{4}[A-Z]{1}$", value):
            raise serializers.ValidationError(
                "Please enter a valid PAN number"
            )
        return value
    
    pincode = serializers.CharField(required=True)
    def validate_pincode(self, value):
        if not re.match(r"^[0-9]{6}$", value):
            raise serializers.ValidationError(
                "Please enter a valid 6-digit pincode"
            )
        return value

    def validate_profile_pic(self, value):
        valid_extensions = ["jpg", "jpeg", "png"]
        ext = value.name.split(".")[-1].lower()

        if ext not in valid_extensions:
            raise serializers.ValidationError(
                "Invalid file format. Only JPG, JPEG, PNG allowed."
            )

        if value.size > 2 * 1024 * 1024:
            raise serializers.ValidationError(
                "Profile picture size must be less than 2MB"
            )

        return value

    def validate_full_name(self, value):
        if not re.match(r"^[A-Za-z ]+$", value):
            raise serializers.ValidationError(
                "Please enter a valid full name (alphabets only)"
            )

        if len(value) < 3 or len(value) > 50:
            raise serializers.ValidationError(
                "Full name must be between 3 and 50 characters"
            )
        return value

    def validate_mobile(self, value):
        if not re.match(r"^\d{10}$", value):
            raise serializers.ValidationError(
                "Please enter a valid 10-digit mobile number"
            )
        return value

  
    gender = serializers.ChoiceField(
        choices=["male", "female", "other"],
        required=True,
        error_messages={
            "required": "Please select gender",
            "invalid_choice": "Please select gender"
        }
    )


    def validate_gender(self, value):
        if value.lower() not in ["male", "female"]:
            raise serializers.ValidationError(
                "Please select gender"
            )
        return value


    def validate_dob(self, value):
        today = date.today()
        age = today.year - value.year - (
            (today.month, today.day) < (value.month, value.day)
        )
        if age < 18:
            raise serializers.ValidationError(
                "You must be 18 years or older"
            )
        return value
    
    def validate_alternate_mobile(self, value):
        
        if not value:
            return value

        if len(value) > 5:
            raise serializers.ValidationError(
                "Maximum 5 alternate contact numbers allowed"
            )

        for num in value:
            if not re.match(r"^[0-9]{10}$", num):
                raise serializers.ValidationError(
                    "Please enter valid 10-digit alternate numbers"
                )
        return value

    def validate_address(self, value):
        if len(value) < 5 or len(value) > 150:
            raise serializers.ValidationError(
                "Please enter a valid address"
            )

        if not re.match(r"^[A-Za-z0-9\s,./#-]+$", value):
            raise serializers.ValidationError(
                "Address contains invalid characters"
            )
        return value
    
    

    def validate_social_links(self, value):
        allowed = ["facebook", "linkedin", "instagram", "x"]

        # If client sent a JSON string, try to parse it
        if isinstance(value, str):
            try:
                parsed = json.loads(value)
                value = parsed
            except Exception:
                # Treat plain string as a single URL and infer platform
                url = value.strip()
                platform = None
                if "facebook.com" in url:
                    platform = "facebook"
                elif "linkedin.com" in url:
                    platform = "linkedin"
                elif "instagram.com" in url:
                    platform = "instagram"
                elif "x.com" in url or "twitter.com" in url:
                    platform = "x"
                else:
                    raise serializers.ValidationError("Please enter a valid social link")

                value = [{"platform": platform, "url": url}]

        if not isinstance(value, (list, tuple)):
            raise serializers.ValidationError("Value must be valid JSON.")

        for item in value:
            if not isinstance(item, dict):
                raise serializers.ValidationError("Invalid social link format")

            pf = item.get("platform", "").lower()
            url = item.get("url", "")
            if pf not in allowed:
                raise serializers.ValidationError("Please enter a valid social link")

            if not re.match(r"^https?:\/\/", url):
                raise serializers.ValidationError("Please enter a valid social link")

        return value

    

    def validate_aadhar(self, value):
        if value and not re.match(r"^[0-9]{12}$", value):
            raise serializers.ValidationError(
                "Please enter a valid Aadhar number"
            )
        return value

    donor_type = serializers.ChoiceField(
    choices=DonorProfile.DONOR_TYPE_CHOICES
    )

    # Accept donation_frequency as flexible input (case-insensitive, dashes/underscores)
    donation_frequency = serializers.CharField(required=False, allow_null=True)

    def validate_donor_type(self, value):
        allowed = ["individual", "corporate", "association"]
        if value.lower() not in allowed:
            raise serializers.ValidationError(
                "Please select a donor type"
            )
        return value


    def validate_donation_frequency(self, value):
        if not value:
            return value
        # normalize common variants
        v = str(value).strip().lower().replace("_", "-")
        # map display-like inputs to canonical stored values
        mapping = {
            "one-time": "one_time",
            "one time": "one_time",
            "one_time": "one_time",
            "monthly": "monthly",
            "quarterly": "quarterly",
            "yearly": "yearly",
        }
        if v in mapping:
            return mapping[v]

        raise serializers.ValidationError("Please select a valid donation frequency")
    
    def validate_mobile(self, value):
        if not re.match(r"^[0-9]{10}$", value):
            raise serializers.ValidationError(
                "Please enter a valid 10-digit mobile number"
            )
        return value
    

    def update(self, instance, validated_data):
        # Mobile non-editable if verified
        if (
            "mobile" in validated_data
            and getattr(instance, "mobile_verified", False)
        ):
            raise serializers.ValidationError(
                {"mobile": "Mobile number cannot be edited"}
            )

        # Email non-editable if verified
        if (
            "email" in validated_data
            and getattr(instance, "email_verified", False)
        ):
            raise serializers.ValidationError(
                {"email": "Email cannot be edited"}
            )

        return super().update(instance, validated_data)

    

    def get_profile_pic(self, obj):
        if obj.profile_pic:
            request = self.context.get("request")
            return request.build_absolute_uri(obj.profile_pic.url)
        return None
    
    
    
    class Meta:
            model = DonorProfile
            exclude = [ "user", "created_at","delete_requested",
                        "delete_requested_at",
                        "delete_reason",
                        "is_delete_requested"]

    def to_representation(self, instance):
        """Remove automatic numeric `id` from API output and keep `donor_id` only."""
        data = super().to_representation(instance)
        data.pop("id", None)
        return data



#charityblogs 
class CharityBlogListSerializer(serializers.ModelSerializer):
    category_type = serializers.CharField(
        source="category_type.category_type_name",
        read_only=True
    )
    blog_type = serializers.CharField(
        source="blog_type.blog_type_name",
        read_only=True
    )
    total_likes = serializers.SerializerMethodField()
    total_views = serializers.IntegerField(
        source="view_count",
        read_only=True
    )
    cover_image = serializers.SerializerMethodField()

    class Meta:
        model = CharityBlog
        fields = (
            "id",
            "title",
            "short_description",
            "category_type",
            "blog_type",
            "publish_date",
            "cover_image",
            "featured_blog",
            "total_likes",
            "total_views",
        )

    def get_total_likes(self, obj):
        return CharityBlogLike.objects.filter(blog=obj).count()

    def get_cover_image(self, obj):
        if obj.cover_image:
            request = self.context.get("request")
            try:
                return request.build_absolute_uri(obj.cover_image.url)
            except Exception:
                return obj.cover_image.url
        return None
    

class CharityBlogDetailSerializer(serializers.ModelSerializer):
    category_type = serializers.CharField(
        source="category_type.category_type_name",
        read_only=True
    )
    blog_type = serializers.CharField(
        source="blog_type.blog_type_name",
        read_only=True
    )
    total_likes = serializers.SerializerMethodField()
    total_reports = serializers.SerializerMethodField()
    total_views = serializers.IntegerField(
        source="view_count",
        read_only=True
    )
    published_by = serializers.SerializerMethodField()
    cover_image = serializers.SerializerMethodField()
    media_attachments = serializers.SerializerMethodField()
    created_by = serializers.SerializerMethodField()

    class Meta:
        model = CharityBlog
        fields = (
            "id",
            "title",
            "short_description",
            "main_content",
            "category_type",
            "blog_type",
            "profile_type",
            "publish_status",
            "publish_date",
            "featured_blog",
            "cover_image",
            "media_attachments",
            "total_views",
            "total_likes",
            "total_reports",
            "created_by",
            "created_at",
            "updated_at",
            "status_change_reason",
            "published_by",
        )

    def get_total_likes(self, obj):
        return CharityBlogLike.objects.filter(blog=obj).count()

    def get_total_reports(self, obj):
        return obj.reports.count()

    def get_cover_image(self, obj):
        if obj.cover_image:
            request = self.context.get("request")
            try:
                return request.build_absolute_uri(obj.cover_image.url)
            except Exception:
                return obj.cover_image.url
        return None

    def get_media_attachments(self, obj):
        request = self.context.get("request")
        additional_images = []
        for img in obj.additional_images.all():
            try:
                additional_images.append(request.build_absolute_uri(img.additional_image.url))
            except Exception:
                additional_images.append(img.additional_image.url)
        return {
            "additional_images": additional_images,
            "video_file": (request.build_absolute_uri(obj.video_file.url) if obj.video_file and request else (obj.video_file.url if obj.video_file else None)),
            "video_url": obj.video_url,
            "pdf_attachment": (request.build_absolute_uri(obj.pdf_attachment.url) if obj.pdf_attachment and request else (obj.pdf_attachment.url if obj.pdf_attachment else None))
        }

    def get_created_by(self, obj):
        if obj.author:
            return {"id": obj.author.id, "mobile": obj.author.mobile, "role": obj.author.role}
        return None

    def get_published_by(self, obj):
        return "Published by Lokarth Organisation"




#donorblogs



class DonorBlogListSerializer(serializers.ModelSerializer):
    category_type = serializers.CharField(
        source="category_type.category_type_name",
        read_only=True
    )
    blog_type = serializers.CharField(
        source="blog_type.blog_type_name",
        read_only=True
    )
    total_likes = serializers.SerializerMethodField()
    total_views = serializers.IntegerField(
        source="view_count",
        read_only=True
    )
    cover_image = serializers.SerializerMethodField()

    class Meta:
        model = DonorBlog
        fields = (
            "id",
            "title",
            "short_description",
            "category_type",
            "blog_type",
            "publish_date",
            "cover_image",
            "featured_blog",
            "total_likes",
            "total_views",
        )

    def get_total_likes(self, obj):
        return DonorBlogLike.objects.filter(blog=obj).count()

    def get_cover_image(self, obj):
        if obj.cover_image:
            request = self.context.get("request")
            try:
                return request.build_absolute_uri(obj.cover_image.url)
            except Exception:
                return obj.cover_image.url
        return None
    

class DonorBlogDetailSerializer(serializers.ModelSerializer):
    category_type = serializers.CharField(
        source="category_type.category_type_name",
        read_only=True
    )
    blog_type = serializers.CharField(
        source="blog_type.blog_type_name",
        read_only=True
    )
    total_likes = serializers.SerializerMethodField()
    total_reports = serializers.SerializerMethodField()
    total_views = serializers.IntegerField(
        source="view_count",
        read_only=True
    )
    published_by = serializers.SerializerMethodField()
    cover_image = serializers.SerializerMethodField()
    media_attachments = serializers.SerializerMethodField()
    created_by = serializers.SerializerMethodField()

    class Meta:
        model = DonorBlog
        fields = (
            "id",
            "title",
            "short_description",
            "main_content",
            "category_type",
            "blog_type",
            "profile_type",
            "publish_status",
            "publish_date",
            "featured_blog",
            "cover_image",
            "media_attachments",
            "total_views",
            "total_likes",
            "total_reports",
            "created_by",
            "created_at",
            "updated_at",
            "status_change_reason",
            "published_by",
        )

    def get_total_likes(self, obj):
        return DonorBlogLike.objects.filter(blog=obj).count()

    def get_total_reports(self, obj):
        return obj.reports.count()

    def get_cover_image(self, obj):
        if obj.cover_image:
            request = self.context.get("request")
            try:
                return request.build_absolute_uri(obj.cover_image.url)
            except Exception:
                return obj.cover_image.url
        return None

    def get_media_attachments(self, obj):
        request = self.context.get("request")
        additional_images = []
        for img in obj.additional_images.all():
            try:
                additional_images.append(request.build_absolute_uri(img.additional_image.url))
            except Exception:
                additional_images.append(img.additional_image.url)
        return {
            "additional_images": additional_images,
            "video_file": (request.build_absolute_uri(obj.video_file.url) if obj.video_file and request else (obj.video_file.url if obj.video_file else None)),
            "video_url": obj.video_url,
            "pdf_attachment": (request.build_absolute_uri(obj.pdf_attachment.url) if obj.pdf_attachment and request else (obj.pdf_attachment.url if obj.pdf_attachment else None))
        }

    def get_created_by(self, obj):
        if obj.author:
            return {"id": obj.author.id, "mobile": obj.author.mobile, "role": obj.author.role}
        return None

    def get_published_by(self, obj):
        return "Published by Lokarth Organisation"
