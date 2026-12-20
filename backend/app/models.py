from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


class Author(db.Model):
    __tablename__ = 'authors'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    country = db.Column(db.String(120))
    biography = db.Column(db.Text)
    birth_year = db.Column(db.Integer)
    is_deleted = db.Column(db.Boolean, default=False, nullable=False)

    books = db.relationship(
        'Book',
        backref='author',
        lazy=True,
        cascade="all, delete-orphan"
    )


class Book(db.Model):
    __tablename__ = 'books'

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    year = db.Column(db.Integer)
    genre = db.Column(db.String(100))
    publisher = db.Column(db.String(150))
    isbn = db.Column(db.String(32))
    author_id = db.Column(db.Integer, db.ForeignKey('authors.id'), nullable=False)
    is_deleted = db.Column(db.Boolean, default=False, nullable=False)