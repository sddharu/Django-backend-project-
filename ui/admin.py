from django.contrib import admin
from .models import (
    CharityBlog, DonorProfile, CharityProfile, OTP, PasswordOTP, 
    CharityBlogCategoryType, CharityBlogType, CharityBlogLike, CharityBlogReport, CharityBlogAdditionalImage, DonorBlog, DonorBlogLike, DonorBlogReport, DonorBlogAdditionalImage, DonorBlogType, DonorBlogCategoryType
)

# =====================
# CharityCharityBlogCategoryType Admin
# =====================
@admin.register(CharityBlogCategoryType)
class CharityBlogCategoryTypeAdmin(admin.ModelAdmin):
    list_display = ('id', 'category_type_name', 'category_type_code', 'status', 'display_order', 'created_date')
    list_filter = ('status', 'created_date')
    search_fields = ('category_type_name', 'category_type_code')
    ordering = ('display_order', 'category_type_name')
    fieldsets = (
        ('Basic Information', {
            'fields': ('category_type_name', 'category_type_code', 'description')
        }),
        ('Settings', {
            'fields': ('status', 'display_order')
        }),
        ('Metadata', {
            'fields': ('created_by', 'created_date', 'last_updated_by', 'last_updated_date'),
            'classes': ('collapse',)
        }),
    )
    readonly_fields = ('created_date', 'last_updated_date')

# =====================
# CharityBlogType Admin
# =====================
@admin.register(CharityBlogType)
class CharityBlogTypeAdmin(admin.ModelAdmin):
    list_display = ('id', 'blog_type_name', 'blog_type_code', 'status', 'visible_to_donor', 'visible_to_charity', 'display_order')
    list_filter = ('status', 'visible_to_donor', 'visible_to_charity', 'created_date')
    search_fields = ('blog_type_name', 'blog_type_code')
    ordering = ('display_order', 'blog_type_name')
    fieldsets = (
        ('Basic Information', {
            'fields': ('blog_type_name', 'blog_type_code', 'description')
        }),
        ('Visibility', {
            'fields': ('visible_to_donor', 'visible_to_charity', 'show_as_filter')
        }),
        ('Settings', {
            'fields': ('status', 'display_order')
        }),
        ('Metadata', {
            'fields': ('created_by', 'created_date', 'last_updated_by', 'last_updated_date'),
            'classes': ('collapse',)
        }),
    )
    readonly_fields = ('created_date', 'last_updated_date')

# =====================
# Blog Admin
# =====================
@admin.register(CharityBlog)
class BlogAdmin(admin.ModelAdmin):
    list_display = ('id', 'title', 'blog_type', 'category_type', 'author', 'publish_status', 'featured_blog', 'created_at')
    list_filter = ('blog_type', 'category_type', 'publish_status', 'featured_blog', 'created_at')
    search_fields = ('title', 'main_content')
    readonly_fields = ('created_at', 'updated_at', 'view_count')
    fieldsets = (
        ('Basic Information', {
            'fields': ('title', 'short_description', 'main_content', 'author')
        }),
        ('Media', {
            'fields': ('cover_image', 'video_file', 'video_url', 'pdf_attachment')
        }),
        ('Classification', {
            'fields': ('blog_type', 'category_type', 'profile_type')
        }),
        ('Publishing', {
            'fields': ('publish_status', 'publish_date', 'featured_blog', 'status_change_reason')
        }),
        ('Metadata', {
            'fields': ('view_count', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

#donorblogs

@admin.register(DonorBlogCategoryType)
class DonorBlogCategoryTypeAdmin(admin.ModelAdmin):
    list_display = ('id', 'category_type_name', 'category_type_code', 'status', 'display_order', 'created_date')
    list_filter = ('status', 'created_date')
    search_fields = ('category_type_name', 'category_type_code')
    ordering = ('display_order', 'category_type_name')
    fieldsets = (
        ('Basic Information', {
            'fields': ('category_type_name', 'category_type_code', 'description')
        }),
        ('Settings', {
            'fields': ('status', 'display_order')
        }),
        ('Metadata', {
            'fields': ('created_by', 'created_date', 'last_updated_by', 'last_updated_date'),
            'classes': ('collapse',)
        }),
    )
    readonly_fields = ('created_date', 'last_updated_date')

# =====================
# donorBlogType Admin
# =====================
@admin.register(DonorBlogType)
class DonorBlogTypeAdmin(admin.ModelAdmin):
    list_display = ('id', 'blog_type_name', 'blog_type_code', 'status', 'visible_to_donor', 'visible_to_charity', 'display_order')
    list_filter = ('status', 'visible_to_donor', 'visible_to_charity', 'created_date')
    search_fields = ('blog_type_name', 'blog_type_code')
    ordering = ('display_order', 'blog_type_name')
    fieldsets = (
        ('Basic Information', {
            'fields': ('blog_type_name', 'blog_type_code', 'description')
        }),
        ('Visibility', {
            'fields': ('visible_to_donor', 'visible_to_charity', 'show_as_filter')
        }),
        ('Settings', {
            'fields': ('status', 'display_order')
        }),
        ('Metadata', {
            'fields': ('created_by', 'created_date', 'last_updated_by', 'last_updated_date'),
            'classes': ('collapse',)
        }),
    )
    readonly_fields = ('created_date', 'last_updated_date')

# =====================
# Blog Admin
# =====================
@admin.register(DonorBlog)
class BlogAdmin(admin.ModelAdmin):
    list_display = ('id', 'title', 'blog_type', 'category_type', 'author', 'publish_status', 'featured_blog', 'created_at')
    list_filter = ('blog_type', 'category_type', 'publish_status', 'featured_blog', 'created_at')
    search_fields = ('title', 'main_content')
    readonly_fields = ('created_at', 'updated_at', 'view_count')
    fieldsets = (
        ('Basic Information', {
            'fields': ('title', 'short_description', 'main_content', 'author')
        }),
        ('Media', {
            'fields': ('cover_image', 'video_file', 'video_url', 'pdf_attachment')
        }),
        ('Classification', {
            'fields': ('blog_type', 'category_type', 'profile_type')
        }),
        ('Publishing', {
            'fields': ('publish_status', 'publish_date', 'featured_blog', 'status_change_reason')
        }),
        ('Metadata', {
            'fields': ('view_count', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

