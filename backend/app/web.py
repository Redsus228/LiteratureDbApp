from flask import Blueprint, render_template, request, redirect, url_for, flash
from .models import db, Book, Author

web_bp = Blueprint('web', __name__, template_folder='templates')
ALLOWED_SORT = {'title', 'year', 'author', 'id'}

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
    if field not in ALLOWED_SORT:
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

        db.session.add(Book(title=title, year=year, author_id=author_id))
        db.session.commit()
        flash('Книга добавлена', 'success')
        return redirect(url_for('web.index'))

    return render_template('add_book.html', authors=authors, form={})

@web_bp.route('/authors')
def list_authors():
    return render_template(
        'authors.html',
        authors=Author.query.filter_by(is_deleted=False).order_by(Author.name).all()
    )

@web_bp.route('/authors/add', methods=['GET', 'POST'])
def add_author():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        if not name:
            flash('Имя автора обязательно', 'error')
            return render_template('add_author.html', form=request.form), 400
        db.session.add(Author(name=name))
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
        if not name:
            flash('Имя автора обязательно', 'error')
            return render_template('edit_author.html', author=author), 400
        author.name = name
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