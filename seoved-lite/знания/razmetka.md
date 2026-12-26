# Готовые блоки разметки schema.org

Вставлять в `<head>` или в конец `<body>` внутри `<script type="application/ld+json">`.
Все значения в угловых скобках заменять на реальные. **Выдуманных данных не ставить
никогда** - разметка с ложными фактами хуже, чем её отсутствие: и Яндекс, и модели
сверяют её с видимым текстом страницы.

Правило: то, что написано в разметке, должно быть видно человеку на странице.

---

## Отель, база отдыха, гостевой дом

```html
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "Hotel",
  "name": "<Точное название как на вывеске и в Яндекс Бизнесе>",
  "description": "<Одно предложение: что это и для кого>",
  "url": "<https://адрес-сайта>",
  "telephone": "+7XXXXXXXXXX",
  "email": "<почта>",
  "priceRange": "<от 4500 ₽>",
  "address": {
    "@type": "PostalAddress",
    "streetAddress": "<улица, дом>",
    "addressLocality": "<город>",
    "addressRegion": "<область>",
    "postalCode": "<индекс>",
    "addressCountry": "RU"
  },
  "geo": {
    "@type": "GeoCoordinates",
    "latitude": "<широта>",
    "longitude": "<долгота>"
  },
  "checkinTime": "14:00",
  "checkoutTime": "12:00",
  "numberOfRooms": "<число>",
  "amenityFeature": [
    {"@type": "LocationFeatureSpecification", "name": "Завтрак включён", "value": true},
    {"@type": "LocationFeatureSpecification", "name": "Парковка", "value": true},
    {"@type": "LocationFeatureSpecification", "name": "Wi-Fi", "value": true}
  ],
  "image": ["<https://адрес-фото-1>", "<https://адрес-фото-2>"],
  "sameAs": ["<ссылка на карточку в Яндекс Картах>", "<ссылка на 2ГИС>"]
}
</script>
```

## Ресторан, кафе, банкетный зал

```html
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "Restaurant",
  "name": "<Название>",
  "servesCuisine": "<Русская, европейская>",
  "priceRange": "<средний чек 1500 ₽>",
  "url": "<https://адрес-сайта>",
  "telephone": "+7XXXXXXXXXX",
  "acceptsReservations": "True",
  "menu": "<https://адрес-страницы-меню>",
  "address": {
    "@type": "PostalAddress",
    "streetAddress": "<улица, дом>",
    "addressLocality": "<город>",
    "addressCountry": "RU"
  },
  "openingHoursSpecification": [{
    "@type": "OpeningHoursSpecification",
    "dayOfWeek": ["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday"],
    "opens": "12:00",
    "closes": "23:00"
  }],
  "image": ["<https://адрес-фото>"]
}
</script>
```

## Фитнес-клуб, студия, спортивный центр

```html
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "ExerciseGym",
  "name": "<Название>",
  "url": "<https://адрес-сайта>",
  "telephone": "+7XXXXXXXXXX",
  "priceRange": "<от 2900 ₽ в месяц>",
  "address": {
    "@type": "PostalAddress",
    "streetAddress": "<улица, дом>",
    "addressLocality": "<город>",
    "addressCountry": "RU"
  },
  "openingHoursSpecification": [{
    "@type": "OpeningHoursSpecification",
    "dayOfWeek": ["Monday","Tuesday","Wednesday","Thursday","Friday"],
    "opens": "07:00", "closes": "23:00"
  }],
  "hasOfferCatalog": {
    "@type": "OfferCatalog",
    "name": "Абонементы",
    "itemListElement": [{
      "@type": "Offer",
      "name": "<Безлимит на месяц>",
      "price": "<2900>",
      "priceCurrency": "RUB"
    }]
  }
}
</script>
```

## Блок вопрос-ответ (самое ценное для нейросетей)

Вопросы брать **реальные** - те, что клиенты задают администратору. Ответ коротким
предложением, потом уточнение.

```html
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "FAQPage",
  "mainEntity": [
    {
      "@type": "Question",
      "name": "<Во сколько заезд и выезд?>",
      "acceptedAnswer": {
        "@type": "Answer",
        "text": "<Заезд с 14:00, выезд до 12:00. Ранний заезд - 50% стоимости суток, по согласованию.>"
      }
    },
    {
      "@type": "Question",
      "name": "<Можно с животными?>",
      "acceptedAnswer": {
        "@type": "Answer",
        "text": "<Да, до 10 кг, доплата 500 ₽ в сутки. Предупредить при бронировании.>"
      }
    }
  ]
}
</script>
```

Обязательное условие: те же вопросы и ответы должны быть **видны на странице**.
Разметка без видимого блока - нарушение, за него убирают расширенный сниппет.

## Статья с автором

```html
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "Article",
  "headline": "<Заголовок статьи, до 110 символов>",
  "description": "<Одно предложение о чём материал>",
  "datePublished": "2026-08-04",
  "dateModified": "2026-08-04",
  "author": {
    "@type": "Person",
    "name": "<Имя Фамилия>",
    "jobTitle": "<должность>",
    "description": "<опыт одной строкой: сколько лет в теме, чем занимается>",
    "url": "<ссылка на страницу автора>"
  },
  "publisher": {
    "@type": "Organization",
    "name": "<Название компании>",
    "logo": {"@type": "ImageObject", "url": "<https://адрес-логотипа>"}
  },
  "image": "<https://адрес-картинки-статьи>",
  "mainEntityOfPage": {"@type": "WebPage", "@id": "<https://адрес-статьи>"}
}
</script>
```

## Навигационная цепочка

```html
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "BreadcrumbList",
  "itemListElement": [
    {"@type": "ListItem", "position": 1, "name": "Главная", "item": "<https://сайт/>"},
    {"@type": "ListItem", "position": 2, "name": "<Раздел>", "item": "<https://сайт/razdel/>"},
    {"@type": "ListItem", "position": 3, "name": "<Страница>"}
  ]
}
</script>
```

## Услуга с ценой

```html
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "Service",
  "name": "<Название услуги>",
  "description": "<Что входит>",
  "provider": {"@type": "Organization", "name": "<Компания>"},
  "areaServed": {"@type": "City", "name": "<Город>"},
  "offers": {
    "@type": "Offer",
    "price": "<число без пробелов>",
    "priceCurrency": "RUB",
    "availability": "https://schema.org/InStock"
  }
}
</script>
```

---

## Образец llms.txt

Класть в корень сайта, адрес - `<сайт>/llms.txt`. Формат - обычный Markdown.

```markdown
# <Название компании>

> <Одно предложение: что за бизнес, где находится, для кого.>

<Абзац на 3–4 предложения: чем занимается, ключевые факты с цифрами -
вместимость, цены от, часы работы, адрес, телефон.>

## Основные страницы

- [<Название страницы>](<https://адрес>): <что на ней узнать>
- [Цены](<https://адрес>): <актуальные тарифы на 2026 год>
- [Контакты](<https://адрес>): <адрес, телефон, часы работы>

## Частые вопросы

- **<Вопрос>** - <короткий ответ одним предложением.>
```

---

## Проверка после вставки

1. Разметка не должна ломать страницу: открыть в браузере, убедиться, что всё на месте.
2. Проверить синтаксис - запустить `python3 scripts/skaner.py <адрес> рабочее/проверка.json`
   и посмотреть поле `ошибки_разбора`: оно должно быть пустым.
3. Официальные проверялки: валидатор микроразметки Яндекс Вебмастера и
   Rich Results Test у Google.
4. Убедиться, что все факты из разметки видны на самой странице.
