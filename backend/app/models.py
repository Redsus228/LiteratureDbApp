from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


class Author(db.Model):
    """Модель автора литературных произведений."""

    __tablename__ = 'authors'

    id = db.Column(db.Integer, primary_key=True)

    name = db.Column(db.String(120), nullable=False)
    country = db.Column(db.String(120))

    birth_year = db.Column(db.Integer)
    death_year = db.Column(db.Integer)

    is_deleted = db.Column(
        db.Boolean,
        nullable=False,
        default=False
    )

    books = db.relationship(
        'Book',
        back_populates='author'
    )

    __table_args__ = (
        db.CheckConstraint(
            'birth_year IS NULL OR birth_year > 0',
            name='check_author_birth_year'
        ),
        db.CheckConstraint(
            'death_year IS NULL OR death_year > 0',
            name='check_author_death_year'
        ),
        db.CheckConstraint(
            'birth_year IS NULL OR death_year IS NULL '
            'OR death_year >= birth_year',
            name='check_author_years'
        ),
    )


class Book(db.Model):
    """Модель литературного произведения."""

    __tablename__ = 'books'

    id = db.Column(db.Integer, primary_key=True)

    title = db.Column(db.String(200), nullable=False)
    genre = db.Column(db.String(100))

    year = db.Column(db.Integer)
    page_count = db.Column(db.Integer)
    circulation = db.Column(db.Integer)

    author_id = db.Column(
        db.Integer,
        db.ForeignKey('authors.id'),
        nullable=False,
        index=True
    )

    is_deleted = db.Column(
        db.Boolean,
        nullable=False,
        default=False
    )

    author = db.relationship(
        'Author',
        back_populates='books'
    )

    __table_args__ = (
        db.CheckConstraint(
            'year IS NULL OR year > 0',
            name='check_book_year'
        ),
        db.CheckConstraint(
            'page_count IS NULL OR page_count > 0',
            name='check_book_page_count'
        ),
        db.CheckConstraint(
            'circulation IS NULL OR circulation >= 0',
            name='check_book_circulation'
        ),
    )
