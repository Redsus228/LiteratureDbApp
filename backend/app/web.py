from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    url_for
)
from sqlalchemy.exc import SQLAlchemyError

from .models import db, Author, Book
from . import services

web_bp = Blueprint(
    'web',
    __name__,
    template_folder='templates'
)


# Обработка ошибок базы данных

@web_bp.errorhandler(SQLAlchemyError)
def database_error(error):
    db.session.rollback()

    current_app.logger.exception(
        'Ошибка работы с базой данных'
    )

    return 'Ошибка работы с базой данных', 500


# Каталог литературных произведений

@web_bp.route('/')
def index():
    q = request.args.get('q', '').strip()
    sort = request.args.get('sort', 'title')
    author_id = request.args.get('author_id', type=int)

    try:
        books = services.get_books(
            q=q,
            author_id=author_id,
            sort=sort
        )
    except ValueError as error:
        abort(400, description=str(error))

    authors = services.get_authors()

    return render_template(
        'books.html',
        books=books,
        authors=authors,
        q=q,
        sort=sort,
        author_id=author_id
    )


# Список авторов

@web_bp.route('/authors')
def list_authors():
    sort = request.args.get('sort', 'name')

    try:
        authors = services.get_authors(sort=sort)
    except ValueError as error:
        abort(400, description=str(error))

    return render_template(
        'authors.html',
        authors=authors,
        sort=sort
    )


# Создание и редактирование книг

def book_form(book=None):
    """Общая обработка формы книги."""

    authors = services.get_authors()

    if request.method == 'POST':
        try:
            services.save_book(request.form, book)

            message = (
                'Книга обновлена'
                if book is not None
                else 'Книга добавлена'
            )

            flash(message, 'success')

            return redirect(url_for('web.index'))

        except ValueError as error:
            flash(str(error), 'error')

            return render_template(
                'book_form.html',
                book=book,
                authors=authors,
                form=request.form
            ), 400

    return render_template(
        'book_form.html',
        book=book,
        authors=authors,
        form=book if book is not None else {}
    )


@web_bp.route('/books/add', methods=['GET', 'POST'])
def add_book():
    return book_form()


@web_bp.route('/books/<int:id>/edit', methods=['GET', 'POST'])
def edit_book(id):
    book = Book.query.filter_by(
        id=id,
        is_deleted=False
    ).first_or_404()

    return book_form(book)


# Создание и редактирование авторов

def author_form(author=None):
    """Общая обработка формы автора."""

    if request.method == 'POST':
        try:
            services.save_author(request.form, author)

            message = (
                'Автор обновлён'
                if author is not None
                else 'Автор добавлен'
            )

            flash(message, 'success')

            return redirect(url_for('web.list_authors'))

        except ValueError as error:
            flash(str(error), 'error')

            return render_template(
                'author_form.html',
                author=author,
                form=request.form
            ), 400

    return render_template(
        'author_form.html',
        author=author,
        form=author if author is not None else {}
    )


@web_bp.route('/authors/add', methods=['GET', 'POST'])
def add_author():
    return author_form()


@web_bp.route('/authors/<int:id>/edit', methods=['GET', 'POST'])
def edit_author(id):
    author = Author.query.filter_by(
        id=id,
        is_deleted=False
    ).first_or_404()

    return author_form(author)


# Мягкое удаление записей

@web_bp.route('/books/<int:id>/delete', methods=['POST'])
def delete_book(id):
    book = Book.query.filter_by(
        id=id,
        is_deleted=False
    ).first_or_404()

    services.delete_book(book)

    flash('Книга перемещена в архив', 'success')

    return redirect(url_for('web.index'))


@web_bp.route('/authors/<int:id>/delete', methods=['POST'])
def delete_author(id):
    author = Author.query.filter_by(
        id=id,
        is_deleted=False
    ).first_or_404()

    services.delete_author(author)

    flash(
        'Автор и его книги перемещены в архив',
        'success'
    )

    return redirect(url_for('web.list_authors'))


# Архив удалённых записей

@web_bp.route('/archive')
def archive():
    books = (
        Book.query
        .filter_by(is_deleted=True)
        .order_by(Book.title)
        .all()
    )

    authors = (
        Author.query
        .filter_by(is_deleted=True)
        .order_by(Author.name)
        .all()
    )

    return render_template(
        'archive.html',
        books=books,
        authors=authors
    )


# Восстановление записей

@web_bp.route('/books/<int:id>/restore', methods=['POST'])
def restore_book(id):
    book = Book.query.filter_by(
        id=id,
        is_deleted=True
    ).first_or_404()

    try:
        services.restore_book(book)

        flash('Книга восстановлена из архива', 'success')

        return redirect(url_for('web.index'))

    except ValueError as error:
        flash(str(error), 'error')

        return redirect(url_for('web.archive'))


@web_bp.route('/authors/<int:id>/restore', methods=['POST'])
def restore_author(id):
    author = Author.query.filter_by(
        id=id,
        is_deleted=True
    ).first_or_404()

    services.restore_author(author)

    flash('Автор восстановлен из архива', 'success')

    return redirect(url_for('web.list_authors'))


# Статистические показатели

@web_bp.route('/stats')
def stats():
    return render_template(
        'stats.html',
        book_stats=services.get_book_stats(),
        author_stats=services.get_author_stats()
    )
