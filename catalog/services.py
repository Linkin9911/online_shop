from django.core.cache import cache

from .models import Product

CACHE_TTL = 60 * 5  # 5 минут — время хранения списка в кеше


def get_products_in_category(category_id):
    """Возвращает список опубликованных продуктов в указанной категории.

    Данные берутся из кеша Redis по ключу category_{id}.
    Если кеш пуст — выполняется запрос к БД и результат сохраняется в кеш.
    """
    cache_key = f'category_{category_id}'
    products = cache.get(cache_key)

    if products is None:
        products = list(
            Product.objects.filter(
                category_id=category_id,
                status=Product.Status.ACTIVE,
            )
        )
        cache.set(cache_key, products, timeout=CACHE_TTL)

    return products


def invalidate_category_cache(product):
    """Сбрасывает кеш списка продуктов для категории конкретного продукта."""
    if product.category_id:
        cache.delete(f'category_{product.category_id}')


def invalidate_category_cache_by_id(category_id):
    """Сбрасывает кеш списка продуктов по ID категории."""
    if category_id:
        cache.delete(f'category_{category_id}')
