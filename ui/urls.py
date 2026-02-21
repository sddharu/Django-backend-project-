#urls.py 
# urls.py
from django.urls import path
from . import views
from .views import (

    onboarding_1,
    onboarding_2,
    onboarding_3,
    
    # Main flow
    global_send_otp,
    global_verify_otp,
    global_donor_dropdowns,
    roles_list,
    # signup,
    # verify_otp,
    select_role,
    donor_onboarding,
    charity_onboarding,
    # Additional auth


    # signin,
    # verify_signin_otp,
    set_password,
    login_with_password,
    #myprofile
    donor_profile_view,
    enable_donor_profile_edit,
    update_donor_profile,
    #profilepicture
    remove_profile_pic,
    upload_profile_pic,
    view_profile_photo,
    #delete
    #delete_account,
    # ui/urls.py
    list_delete_requests,
    delete_account_request,
    cancel_delete_request,
    approve_delete_account,
    reject_delete_account,
    
    #password
    # send_password_otp,
    # verify_password_otp,
    # update_password,
    # send_password_update_otp,
    update_password,
    #forgetpassword


    # forgot_password_request_otp,
    # verify_forgot_password_otp,
    reset_password,

    #charity
    request_charity_delete,
    cancel_charity_delete,
    list_charity_delete_requests,
    approve_charity_delete,
    reject_charity_delete,
    #charityupdatepassword


    # send_charity_password_update_otp,
    update_charity_password,
    #charityblogs
    charity_list_blogs,
    charity_blog_detail,
    charity_toggle_like,
    charity_report_blog,
    charity_create_blog,
    charity_review_blog_list,
    charity_approve_blog,
    charity_reject_blog,
    charity_edit_blog,
    charity_delete_blog,
    charity_share_blog,
    #list_all_blogs_admin

    #donorblogs
    donor_list_blogs,
    donor_blog_detail,
    donor_toggle_like,
    donor_report_blog,
    donor_create_blog,
    donor_review_blog_list,
    donor_approve_blog,
    donor_reject_blog,
    donor_edit_blog,
    donor_delete_blog,
    donor_share_blog,

    charity_blog_master_data,
    donor_blog_master_data,
    guest_both_blog_list,

    #donorStory
    donor_create_story,
    donor_story_detail,
    donor_story_list,
    donor_my_stories,
    donor_toggle_story_like,
    donor_story_report,
    admin_donor_edit_story,
    admin_donor_story_index,
    admin_donor_publish_story,
    admin_donor_approve_story,
    admin_donor_reject_story,
    donor_share_story,
    

    #charity-Story
    charity_create_story,
    charity_story_detail,
    charity_my_stories,
    charity_story_list,
    charity_toggle_story_like,
    charity_story_report,
    admin_charity_edit_story,
    admin_charity_story_index,
    admin_charity_publish_story,
    admin_charity_approve_story,
    admin_charity_reject_story,
    charity_share_story,


    #lokarth admin story
    lokarth_admin_create_story,
    lokarth_admin_toggle_like_story,
    lokarth_admin_story_index,
    lokarth_admin_story_detail,
    lokarth_admin_approve_story,
    lokarth_admin_reject_story,
    lokarth_admin_edit_story,
    lokarth_admin_delete_story,


    )

urlpatterns = [
    #onboarding pages
    path("onboarding/step-1", onboarding_1, name="onboarding_step_1"),
    path("onboarding/step-2", onboarding_2, name="onboarding_step_2"),
    path("onboarding/step-3", onboarding_3, name="onboarding_step_3"),



    path("global-send-otp", global_send_otp, name="global_send_otp"),
    path("global-verify-otp", global_verify_otp, name="global_verify_otp"),
    path("global-donor-dropdowns", global_donor_dropdowns, name="global_donor_dropdowns"),
    path("roles", roles_list, name="roles_list"),
    # =========================
    # MAIN ONBOARDING FLOW
    # =========================
    # Step 1: Sign up with OTP
    # path('signup', signup, name='signup'),
    # path('signup', signup, name='signup_no_slash'),  # Without trailing slash
    
    # # Step 2: Verify OTP
    # path('verify-otp', verify_otp, name='verify_otp'),
    
    # Step 3: Select role (donor or charity)
    path('select-role', select_role, name='select_role'),
    path('select-role', select_role, name='select_role_no_slash'),  # Without trailing slash
    
    # Step 4: Onboarding based on role
    path('onboarding/donor', donor_onboarding, name='donor_onboarding'),
    path('onboarding/charity', charity_onboarding, name='charity_onboarding'),
    
    # =========================
    # ADDITIONAL AUTHENTICATION
    # =========================
    # Sign in with OTP
    # path('signin', signin, name='signin'),
    # path('signin/verify', verify_signin_otp, name='verify_signin_otp'),
    
    # Password authentication
    path('set-password', set_password, name='set_password'),
    path('login-password', login_with_password, name='login_with_password'),
    
    #profile edit/view/update
    path("donor/profile", donor_profile_view,name='donor_profile_view'),
    path("donor/profile/edit-enable", enable_donor_profile_edit,name='enable_donor_profile_edit'),
    path("donor/profile/update", update_donor_profile,name='update_donor_profile'),

    #photo_picture
    path("remove-profile-pic", remove_profile_pic,name='remove_profile_pic'),
    path("upload-profile-pic", upload_profile_pic,name='upload_profile_pic'),
    path("view-profile-pic", view_profile_photo,name='view_profile_photo'),


    #delete_account
    #path("profile/delete-account", delete_account, name="delete-account"),
    # ui/urls.py
    path("admin/delete-requests",list_delete_requests,name="list_delete_requests"),
    path("profile/delete-account", delete_account_request),
    path("crm/delete-account/approve/<int:request_id>/", approve_delete_account),
    path("admin/delete-account/reject/<int:request_id>/", reject_delete_account,name="reject-delete-account"),
    path("profile/cancel-delete",cancel_delete_request,name="cancel_delete_request"),
    


    #passwordchange
    # path("password/send-otp", send_password_otp),
    # path("password/verify-otp", verify_password_otp),
    # path("password/update", update_password),

    # path("send-password-update-otp", send_password_update_otp),
    path("update-password", update_password),


    #forgetpassword
    # path('forgot-password/request-otp', forgot_password_request_otp, name='forgot_password_request_otp'),
    # path("forgot-password/verify-otp", verify_forgot_password_otp),
    path("forgot-password/reset", reset_password),



    path("onboarding/charity", views.charity_onboarding),
    path("charity/profile", views.get_charity_profile),
    path("charity/preferences", views.update_charity_preferences),
    path("charity/profile/update",views.update_charity_profile,name="update_charity_profile"),
    # path("api/auth/charity/request-delete", views.request_account_delete),
    # path("api/admin/approve-delete", views.approve_account_delete),
    path("charity/profile/upload-photo", views.upload_charity_profile_pic),
    path("charity/profile/remove-photo", views.remove_charity_profile_pic),


    path("charity/delete/request",request_charity_delete,name="request_charity_delete"),
    path("charity/delete/cancel",cancel_charity_delete,name="cancel_charity_delete"),
    # ===== ADMIN =====
    path("admin/charity/delete/requests",list_charity_delete_requests,name="list_charity_delete_requests"),
    path("admin/charity/delete/approve/<int:request_id>/",approve_charity_delete,name="approve_charity_delete"),
    path("admin/charity/delete/reject/<int:request_id>/",reject_charity_delete,name="reject_charity_delete"),

    #charityupdatepassword
    # path('charity/send-password-otp', send_charity_password_update_otp, name='send_charity_password_otp'),
    path('charity/update-password', update_charity_password, name='update_charity_password'),

    #charityblogs
    path("charity/blogs/list", charity_list_blogs),
    path("charity/blogs/<int:blog_id>/detail", charity_blog_detail),

    #  Auth actions (donor / charity)
    path("charity/blogs/<int:blog_id>/like", charity_toggle_like),
    path("charity/blogs/<int:blog_id>/report", charity_report_blog),
    path("charity/blogs/<int:blog_id>/share", charity_share_blog),

    # 🧑‍💼 Admin
    path("admin/charity-blogs/create", charity_create_blog),
    path("admin/charity-blogs/review/", charity_review_blog_list),
    path("admin/charity-blogs/<int:blog_id>/edit", charity_edit_blog),
    path("admin/charity-blogs/<int:blog_id>/delete", charity_delete_blog),
    path("admin/charity-blogs/<int:blog_id>/approve", charity_approve_blog),
    path("admin/charity-blogs/<int:blog_id>/reject", charity_reject_blog),


    #donorblogs
    path("donor/blogs/list", donor_list_blogs),
    path("donor/blogs/<int:blog_id>/detail", donor_blog_detail),

    #  Auth actions (donor / charity)
    path("donor/blogs/<int:blog_id>/like", donor_toggle_like),
    path("donor/blogs/<int:blog_id>/report", donor_report_blog),
    path("donor/blogs/<int:blog_id>/share", donor_share_blog),

    # 🧑‍💼 Admin
    path("admin/donor-blogs/create", donor_create_blog),
    path("admin/donor-blogs/review/", donor_review_blog_list),
    path("admin/donor-blogs/<int:blog_id>/edit", donor_edit_blog),
    path("admin/donor-blogs/<int:blog_id>/delete", donor_delete_blog),
    path("admin/donor-blogs/<int:blog_id>/approve", donor_approve_blog),
    path("admin/donor-blogs/<int:blog_id>/reject", donor_reject_blog),

    # 📊 Master data
    path("charity/blog/master-data/", charity_blog_master_data),
    path("donor/blog/master-data/", donor_blog_master_data),


    #bothprofileblogs
    path("guest/blogs/both/", guest_both_blog_list),



    #donorStory 
    path("donor/story/create", donor_create_story),
    path("donor/story/<int:story_id>/detail", donor_story_detail),
    path("donor/story/list", donor_story_list),
    path("donor/story/my-stories", donor_my_stories),
    path("donor/story/<int:story_id>/like", donor_toggle_story_like),
    path("donor/story/<int:story_id>/report", donor_story_report),
    #admin donor story
    path("admin/donor-story/<int:story_id>/edit", admin_donor_edit_story),
    path("admin/donor-story/index", admin_donor_story_index),
    path("admin/donor-story/<int:story_id>/publish", admin_donor_publish_story),
    path("admin/donor-story/<int:story_id>/approve", admin_donor_approve_story),
    path("admin/donor-story/<int:story_id>/reject", admin_donor_reject_story),
    path("donor/story/<int:story_id>/share", donor_share_story),





    #charityStory
    path("charity/story/create", charity_create_story),
    path("charity/story/<str:story_id>/detail", charity_story_detail),
    path("charity/story/my-stories", charity_my_stories),
    path("charity/story/list", charity_story_list),
    path("charity/story/<str:story_id>/like", charity_toggle_story_like),
    path("charity/story/<str:story_id>/report", charity_story_report),
    #admin charity story
    path("admin/charity-story/<str:story_id>/edit", admin_charity_edit_story),
    path("admin/charity-story/index", admin_charity_story_index),
    path("admin/charity-story/<str:story_id>/publish", admin_charity_publish_story),
    path("admin/charity-story/<str:story_id>/approve", admin_charity_approve_story),
    path("admin/charity-story/<str:story_id>/reject", admin_charity_reject_story),
    path("charity/story/<str:story_id>/share", charity_share_story),
    

        
]

# Ensure Lokarth admin story routes are registered (defensive — fixes missing patterns)
urlpatterns += [
    path("admin/lokarth-story/create", views.lokarth_admin_create_story),
    path("admin/lokarth-story/<str:story_id>/like", views.lokarth_admin_toggle_like_story),
    path("admin/lokarth-story/index", views.lokarth_admin_story_index),
    path("admin/lokarth-story/<str:story_id>/detail", views.lokarth_admin_story_detail),
    # path("admin/lokarth-story/<str:story_id>/approve", views.lokarth_admin_approve_story),
    # path("admin/lokarth-story/<str:story_id>/reject", views.lokarth_admin_reject_story),
    path("admin/lokarth-story/<str:story_id>/edit", views.lokarth_admin_edit_story),
    path("admin/lokarth-story/<str:story_id>/delete", views.lokarth_admin_delete_story),
]