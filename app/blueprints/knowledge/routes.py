from flask import abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.blueprints.knowledge import knowledge_bp
from app.extensions import db
from app.models import KnowledgeArticle
from app.utils import role_required


def _article_or_404(article_id: int) -> KnowledgeArticle:
    article = db.session.get(KnowledgeArticle, article_id)
    if article is None or (not article.is_published and current_user.role not in ("admin", "hr")):
        abort(404)
    return article


@knowledge_bp.get("/")
@login_required
def list_articles():
    query = db.select(KnowledgeArticle).where(KnowledgeArticle.is_published.is_(True))
    if current_user.role in ("admin", "hr"):
        query = db.select(KnowledgeArticle)
    search = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    if search:
        pattern = f"%{search}%"
        query = query.where(db.or_(KnowledgeArticle.title.ilike(pattern), KnowledgeArticle.content.ilike(pattern)))
    if category:
        query = query.where(KnowledgeArticle.category == category)
    articles = db.session.scalars(query.order_by(KnowledgeArticle.created_at.desc())).all()
    categories = db.session.scalars(
        db.select(KnowledgeArticle.category).where(KnowledgeArticle.category.is_not(None)).distinct().order_by(KnowledgeArticle.category)
    ).all()
    return render_template("knowledge/list.html", articles=articles, categories=categories, q=search, selected_category=category)


@knowledge_bp.get("/<int:article_id>")
@login_required
def detail(article_id: int):
    return render_template("knowledge/detail.html", article=_article_or_404(article_id))


@knowledge_bp.route("/new", methods=["GET", "POST"])
@login_required
@role_required("admin", "hr")
def create():
    if request.method == "POST":
        title, content = request.form.get("title", "").strip(), request.form.get("content", "").strip()
        if not title or not content:
            flash("Заполните заголовок и текст статьи.", "warning")
        elif len(title) > 200 or len(request.form.get("category", "").strip()) > 50:
            flash("Заголовок или категория превышают допустимую длину.", "warning")
        else:
            article = KnowledgeArticle(title=title, content=content,
                category=request.form.get("category", "").strip() or None, author_id=current_user.id)
            db.session.add(article)
            db.session.commit()
            flash("Статья опубликована.", "success")
            return redirect(url_for("knowledge.detail", article_id=article.id))
    return render_template("knowledge/form.html", article=None)


@knowledge_bp.route("/<int:article_id>/edit", methods=["GET", "POST"])
@login_required
@role_required("admin", "hr")
def edit(article_id: int):
    article = db.session.get(KnowledgeArticle, article_id)
    if article is None:
        abort(404)
    if request.method == "POST":
        title, content = request.form.get("title", "").strip(), request.form.get("content", "").strip()
        category = request.form.get("category", "").strip()
        if not title or not content:
            flash("Заполните заголовок и текст статьи.", "warning")
        elif len(title) > 200 or len(category) > 50:
            flash("Заголовок или категория превышают допустимую длину.", "warning")
        else:
            article.title, article.content, article.category = title, content, category or None
            db.session.commit()
            flash("Изменения сохранены.", "success")
            return redirect(url_for("knowledge.detail", article_id=article.id))
    return render_template("knowledge/form.html", article=article)


@knowledge_bp.post("/<int:article_id>/delete")
@login_required
@role_required("admin", "hr")
def delete(article_id: int):
    article = db.session.get(KnowledgeArticle, article_id)
    if article is None:
        abort(404)
    db.session.delete(article)
    db.session.commit()
    flash("Статья удалена.", "success")
    return redirect(url_for("knowledge.list_articles"))
