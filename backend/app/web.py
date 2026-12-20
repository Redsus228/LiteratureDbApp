from flask import Blueprint, render_template, request, redirect, url_for, flash
from sqlalchemy import func
from .models import db, Book, Author

web_bp = Blueprint('web', __name__, template_folder='templates')

ALLOWED_BOOK_SORT = {
    'id', 'title', 'year', 'author_id',
    'genre', 'publisher', 'isbn',
    'is_deleted', 'author'
}
ALLOWED_AUTHOR_SORT = {'id', 'name', 'country', 'birth_year', 'is_deleted'}


def _filtered_books():
    q = request.args.get('q', '').strip()
    sort = request.args.get('sort', 'title')
    author_id = request.args.get('author_id', type=int)

    query = Book.query.filter(Book.is_deleted == False)
    if q:
        query = query.filter(Book.title.ilike(f"%{q}%"))
    if author_id:
        query = query.filter(Book.author_id == author_id)

    field = sort.lstrip('-')
    if field not in ALLOWED_BOOK_SORT:
        sort, field = 'title', 'title'

    if field == 'author':
        query = query.join(Author, Book.author_id == Author.id)
        column = Author.name
    else:
        column = getattr(Book, field)
    query = query.order_by(column.desc() if sort.startswith('-') else column)

    return query, q, sort, author_id


@web_bp.route('/')
def index():
    query, q, sort, author_id = _filtered_books()
    return render_template(
        'books.html',
        books=query.all(),
        authors=Author.query.filter_by(is_deleted=False).order_by(Author.name).all(),
        q=q, sort=sort, author_id=author_id,
    )


@web_bp.route('/books/add', methods=['GET', 'POST'])
def add_book():
    authors = Author.query.filter_by(is_deleted=False).order_by(Author.name).all()
    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        year_raw = request.form.get('year', '').strip()
        genre = request.form.get('genre', '').strip()
        publisher = request.form.get('publisher', '').strip()
        isbn = request.form.get('isbn', '').strip()
        author_id = request.form.get('author_id', type=int)

        errors = []
        if not title:
            errors.append('Название обязательно')
        if not author_id:
            errors.append('Выберите автора')
        year = None
        if year_raw:
            try:
                year = int(year_raw)
            except ValueError:
                errors.append('Год должен быть числом')

        if errors:
            for e in errors:
                flash(e, 'error')
            return render_template('add_book.html', authors=authors, form=request.form), 400

        db.session.add(Book(
            title=title,
            year=year,
            genre=genre,
            publisher=publisher,
            isbn=isbn,
            author_id=author_id,
        ))
        db.session.commit()
        flash('Книга добавлена', 'success')
        return redirect(url_for('web.index'))

    return render_template('add_book.html', authors=authors, form={})


@web_bp.route('/authors')
def list_authors():
    sort = request.args.get('sort', 'name')
    field = sort.lstrip('-')
    if field not in ALLOWED_AUTHOR_SORT:
        sort, field = 'name', 'name'

    query = Author.query.filter_by(is_deleted=False)
    column = getattr(Author, field)
    query = query.order_by(column.desc() if sort.startswith('-') else column)

    return render_template('authors.html', authors=query.all(), sort=sort)


@web_bp.route('/authors/add', methods=['GET', 'POST'])
def add_author():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        country = request.form.get('country', '').strip()
        biography = request.form.get('biography', '').strip()
        birth_year_raw = request.form.get('birth_year', '').strip()

        errors = []
        if not name:
            errors.append('Имя автора обязательно')
        birth_year = None
        if birth_year_raw:
            try:
                birth_year = int(birth_year_raw)
            except ValueError:
                errors.append('Год рождения должен быть числом')

        if errors:
            for e in errors:
                flash(e, 'error')
            return render_template('add_author.html', form=request.form), 400

        db.session.add(Author(
            name=name,
            country=country,
            biography=biography,
            birth_year=birth_year,
        ))
        db.session.commit()
        flash('Автор добавлен', 'success')
        return redirect(url_for('web.list_authors'))
    return render_template('add_author.html', form={})


@web_bp.route('/books/<int:id>/delete', methods=['POST'])
def delete_book(id):
    book = Book.query.filter_by(id=id, is_deleted=False).first_or_404()
    book.is_deleted = True
    db.session.commit()
    flash('Книга успешно перемещена в архив (мягкое удаление)', 'success')
    return redirect(url_for('web.index'))


@web_bp.route('/authors/<int:id>/delete', methods=['POST'])
def delete_author(id):
    author = Author.query.filter_by(id=id, is_deleted=False).first_or_404()
    author.is_deleted = True
    for book in author.books:
        book.is_deleted = True
    db.session.commit()
    flash('Автор и все его книги перемещены в архив (мягкое удаление)', 'success')
    return redirect(url_for('web.list_authors'))


@web_bp.route('/books/<int:id>/edit', methods=['GET', 'POST'])
def edit_book(id):
    book = Book.query.filter_by(id=id, is_deleted=False).first_or_404()
    authors = Author.query.filter_by(is_deleted=False).order_by(Author.name).all()

    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        year_raw = request.form.get('year', '').strip()
        genre = request.form.get('genre', '').strip()
        publisher = request.form.get('publisher', '').strip()
        isbn = request.form.get('isbn', '').strip()
        author_id = request.form.get('author_id', type=int)

        errors = []
        if not title:
            errors.append('Название обязательно')
        if not author_id:
            errors.append('Выберите автора')
        year = None
        if year_raw:
            try:
                year = int(year_raw)
            except ValueError:
                errors.append('Год должен быть числом')

        if errors:
            for e in errors:
                flash(e, 'error')
            return render_template('edit_book.html', book=book, authors=authors), 400

        book.title = title
        book.year = year
        book.genre = genre
        book.publisher = publisher
        book.isbn = isbn
        book.author_id = author_id
        db.session.commit()
        flash('Книга обновлена', 'success')
        return redirect(url_for('web.index'))

    return render_template('edit_book.html', book=book, authors=authors)


@web_bp.route('/authors/<int:id>/edit', methods=['GET', 'POST'])
def edit_author(id):
    author = Author.query.filter_by(id=id, is_deleted=False).first_or_404()
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        country = request.form.get('country', '').strip()
        biography = request.form.get('biography', '').strip()
        birth_year_raw = request.form.get('birth_year', '').strip()

        errors = []
        if not name:
            errors.append('Имя автора обязательно')
        birth_year = None
        if birth_year_raw:
            try:
                birth_year = int(birth_year_raw)
            except ValueError:
                errors.append('Год рождения должен быть числом')

        if errors:
            for e in errors:
                flash(e, 'error')
            return render_template('edit_author.html', author=author), 400

        author.name = name
        author.country = country
        author.biography = biography
        author.birth_year = birth_year
        db.session.commit()
        flash('Автор обновлен', 'success')
        return redirect(url_for('web.list_authors'))
    return render_template('edit_author.html', author=author)


@web_bp.route('/archive')
def archive():
    return render_template(
        'archive.html',
        books=Book.query.filter_by(is_deleted=True).order_by(Book.title).all(),
        authors=Author.query.filter_by(is_deleted=True).order_by(Author.name).all(),
    )


@web_bp.route('/books/<int:id>/restore', methods=['POST'])
def restore_book(id):
    book = Book.query.filter_by(id=id, is_deleted=True).first_or_404()
    book.is_deleted = False
    db.session.commit()
    flash('Книга восстановлена из архива', 'success')
    return redirect(url_for('web.archive'))


@web_bp.route('/authors/<int:id>/restore', methods=['POST'])
def restore_author(id):
    author = Author.query.filter_by(id=id, is_deleted=True).first_or_404()
    author.is_deleted = False
    db.session.commit()
    flash('Автор восстановлен из архива', 'success')
    return redirect(url_for('web.archive'))


@web_bp.route('/stats')
def stats():
    def num(v):
        return None if v is None else float(v)

    book_row = db.session.query(
        func.count(Book.id),
        func.min(Book.id), func.max(Book.id), func.avg(Book.id),
        func.min(Book.year), func.max(Book.year), func.avg(Book.year),
        func.min(Book.author_id), func.max(Book.author_id), func.avg(Book.author_id),
    ).filter(Book.is_deleted == False).one()

    author_row = db.session.query(
        func.count(Author.id),
        func.min(Author.id), func.max(Author.id), func.avg(Author.id),
        func.min(Author.birth_year), func.max(Author.birth_year), func.avg(Author.birth_year),
    ).filter(Author.is_deleted == False).one()

    book_stats = {
        'count': book_row[0],
        'id': {'min': book_row[1], 'max': book_row[2], 'avg': num(book_row[3])},
        'year': {'min': book_row[4], 'max': book_row[5], 'avg': num(book_row[6])},
        'author_id': {'min': book_row[7], 'max': book_row[8], 'avg': num(book_row[9])},
    }
    author_stats = {
        'count': author_row[0],
        'id': {'min': author_row[1], 'max': author_row[2], 'avg': num(author_row[3])},
        'birth_year': {'min': author_row[4], 'max': author_row[5], 'avg': num(author_row[6])},
    }
    return render_template(
        'stats.html',
        book_stats=book_stats,
        author_stats=author_stats,
    )