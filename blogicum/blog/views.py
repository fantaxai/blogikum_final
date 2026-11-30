from django.shortcuts import get_object_or_404, render, redirect
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.contrib.auth.models import User
from django.core.paginator import Paginator
from django.db.models import Count
from django.views.generic import CreateView, UpdateView, DeleteView
from django.http import Http404

from .models import Category, Post, Comment
from .forms import Profile, PostForm, CommentForm


def index(request):
    post_list = (
        Post.objects.select_related('category', 'location')
        .annotate(comment_count=Count('comment'))
        .filter(
            is_published=True,
            category__is_published=True,
            pub_date__lte=timezone.now()
        )
        .order_by('-pub_date')
    )

    paginator = Paginator(post_list, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    return render(request, 'blog/index.html', {'page_obj': page_obj,},)


def post_detail(request, id):
    post = get_object_or_404(
        Post, pk=id,
    )
    is_author = request.user.is_authenticated and request.user == post.author
    is_active_post = (
        post.is_published and 
        (post.category is None or post.category.is_published) and 
        post.pub_date <= timezone.now()
    )
    
    if not is_active_post and not is_author:
        raise Http404("Публикация не найдена или скрыта автором.")

    form = CommentForm()
    comments = post.comment.all()

    context = {
        'post': post,
        'form': form,
        'comments': comments,
    }

    return render(request, 'blog/detail.html', context)


def category_posts(request, category_slug):
    category = get_object_or_404(
        Category.objects.filter(is_published=True), slug=category_slug
    )
    post_list = (
        category.post_set.select_related('location')
        .annotate(comment_count=Count('comment'))
        .filter(is_published=True, pub_date__lte=timezone.now())
        .order_by('-pub_date')
    )

    paginator = Paginator(post_list, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    return render(
        request,
        'blog/category.html',
        {'category': category, 'page_obj': page_obj,},
    )


def profile(request, username):
    profile_user = get_object_or_404(User, username=username)

    if request.user.is_authenticated and request.user == profile_user:
        posts = profile_user.post_set.annotate(comment_count=Count('comment')).order_by('-pub_date')
    else:
        posts = (
            profile_user.post_set
            .annotate(comment_count=Count('comment'))
            .filter(is_published=True, pub_date__lte=timezone.now())
            .order_by('-pub_date')
        )

    paginator = Paginator(posts, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'profile': profile_user,
        'page_obj': page_obj,
    }
    return render(request, 'blog/profile.html', context)


@login_required
def edit_profile(request):
    form = Profile(request.POST or None, instance=request.user)
    
    if form.is_valid():
        form.save()
        return redirect('blog:profile', username=request.user.username)
    
    return render(request, 'blog/user.html', {'form': form})


@login_required
def add_comment(request, pk):
    post = get_object_or_404(Post, pk=pk)
    form = CommentForm(request.POST)
    if form.is_valid():
        comment = form.save(commit=False)
        comment.author = request.user
        comment.post = post
        comment.save()
    return redirect('blog:post_detail', id=pk)


class PostMixin:
    model = Post
    form_class = PostForm
    template_name = 'blog/create.html'


class PostCreateView(LoginRequiredMixin, PostMixin, CreateView):
    def form_valid(self, form):
        form.instance.author = self.request.user
        return super().form_valid(form)

    def get_success_url(self):
        return reverse('blog:profile', kwargs={'username': self.request.user.username})


class PostUpdateView(LoginRequiredMixin, UserPassesTestMixin, PostMixin, UpdateView):
    def test_func(self):
        post = self.get_object()
        return self.request.user == post.author

    def handle_no_permission(self):
        if self.request.user.is_authenticated:
            return redirect('blog:post_detail', id=self.get_object().id)
        return super().handle_no_permission()

    def get_success_url(self):
        return reverse('blog:post_detail', kwargs={'id': self.object.id})


class PostDeleteView(LoginRequiredMixin, UserPassesTestMixin, DeleteView):
    model = Post
    template_name = 'blog/create.html'
    success_url = reverse_lazy('blog:index')
    def test_func(self):
        post = self.get_object()
        return post.author == self.request.user 

    def handle_no_permission(self):
        return redirect('blog:post_detail', id=self.kwargs['pk'])

    def get_success_url(self):
        return reverse('blog:profile', kwargs={'username': self.request.user.username})


class CommentUpdateView(LoginRequiredMixin, UserPassesTestMixin, UpdateView):
    model = Comment
    form_class = CommentForm
    template_name = 'blog/comment.html'
    pk_url_kwarg = 'comment_id'

    def test_func(self):
        comment = self.get_object()
        return self.request.user == comment.author

    def handle_no_permission(self):
        return redirect('blog:post_detail', id=self.kwargs['post_id'])

    def get_success_url(self):
        return reverse('blog:post_detail', kwargs={'id': self.kwargs['post_id']})


class CommentDeleteView(LoginRequiredMixin, UserPassesTestMixin, DeleteView):
    model = Comment
    template_name = 'blog/comment.html'
    pk_url_kwarg = 'comment_id'

    def test_func(self):
        comment = self.get_object()
        return self.request.user == comment.author

    def handle_no_permission(self):
        return redirect('blog:post_detail', id=self.kwargs['post_id'])

    def get_success_url(self):
        return reverse('blog:post_detail', kwargs={'id': self.kwargs['post_id']})