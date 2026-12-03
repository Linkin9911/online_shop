from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.cache import cache_page

from .forms import ContactForm, ProductForm
from .models import Category, Product
from .services import get_products_in_category, invalidate_category_cache, invalidate_category_cache_by_id


def is_moderator(user):
    return user.is_superuser or user.has_perm('catalog.can_unpublish_product')


# ---------- Основные страницы ----------

def home(request):
    return render(request, 'catalog/home.html')


def contacts(request):
    if request.method == 'POST':
        form = ContactForm(request.POST)
        if form.is_valid():
            name = form.cleaned_data['name']
            messages.success(request, f'Спасибо, {name}! Ваше сообщение отправлено.')
    else:
        form = ContactForm()
    return render(request, 'catalog/contacts.html', {'form': form})


# ---------- CRUD продуктов ----------

def product_list(request):
    products = Product.objects.all()
    return render(request, 'catalog/product_list.html', {'products': products})


@cache_page(60 * 15)  # кеш страницы продукта на 15 минут
def product_detail(request, pk):
    product = get_object_or_404(Product, pk=pk)
    return render(request, 'catalog/product_detail.html', {'product': product})


def products_by_category(request, pk):
    category = get_object_or_404(Category, pk=pk)
    products = get_products_in_category(pk)
    return render(
        request,
        'catalog/product_by_category.html',
        {'category': category, 'products': products},
    )


@login_required
def product_create(request):
    if request.method == 'POST':
        form = ProductForm(request.POST, request.FILES)
        if form.is_valid():
            product = form.save(commit=False)
            product.owner = request.user  # привязываем товар к авторизованному пользователю
            product.save()
            invalidate_category_cache(product)
            messages.success(request, 'Продукт создан и отправлен на модерацию.')
            return redirect('catalog:product_list')
    else:
        form = ProductForm()
    return render(request, 'catalog/product_form.html', {'form': form})


@login_required
def product_update(request, pk):
    product = get_object_or_404(Product, pk=pk)

    if product.owner != request.user and not is_moderator(request.user):
        messages.error(request, 'У вас нет прав на редактирование этого продукта.')
        return redirect('catalog:product_detail', pk=pk)

    old_category_id = product.category_id  # запоминаем категорию до изменений

    if request.method == 'POST':
        form = ProductForm(request.POST, request.FILES, instance=product)
        if form.is_valid():
            form.save()
            invalidate_category_cache(product)
            if old_category_id != product.category_id:
                invalidate_category_cache_by_id(old_category_id)
            messages.success(request, 'Продукт обновлён.')
            return redirect('catalog:product_detail', pk=pk)
    else:
        form = ProductForm(instance=product)
    return render(request, 'catalog/product_form.html', {'form': form})


@login_required
def product_delete(request, pk):
    product = get_object_or_404(Product, pk=pk)

    if product.owner != request.user and not request.user.has_perm('catalog.delete_product'):
        messages.error(request, 'У вас нет прав на удаление этого продукта.')
        return redirect('catalog:product_detail', pk=pk)

    if request.method == 'POST':
        category_id = product.category_id
        product.delete()
        invalidate_category_cache_by_id(category_id)
        messages.success(request, 'Продукт удалён.')
        return redirect('catalog:product_list')
    return render(request, 'catalog/product_delete.html', {'product': product})


# ---------- Модерация ----------

@login_required
@permission_required('catalog.can_unpublish_product', raise_exception=True)
def moderation_list(request):
    products = Product.objects.all().order_by('-pk')
    return render(request, 'catalog/moderation_list.html', {'products': products})


@login_required
@permission_required('catalog.can_unpublish_product', raise_exception=True)
def product_unpublish(request, pk):
    product = get_object_or_404(Product, pk=pk)
    product.status = Product.Status.MODERATION  # снимаем с публикации через статус
    product.save()
    invalidate_category_cache(product)
    messages.success(request, f'Продукт «{product.name}» снят с публикации.')
    return redirect('catalog:moderation_list')


@login_required
@permission_required('catalog.can_unpublish_product', raise_exception=True)
def product_publish(request, pk):
    product = get_object_or_404(Product, pk=pk)
    product.status = Product.Status.ACTIVE  # публикуем через статус
    product.save()
    invalidate_category_cache(product)
    messages.success(request, f'Продукт «{product.name}» опубликован.')
    return redirect('catalog:moderation_list')
