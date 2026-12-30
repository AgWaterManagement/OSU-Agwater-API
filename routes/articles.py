from flask import Blueprint, request
#from apiflask import APIBlueprint
from services.article_service import get_sites, get_authors, search_articles, update_articles, search_resources, get_articles, get_factsheets, get_tools
import psycopg2
from psycopg2.extras import RealDictCursor
import globals
import config

#bp = APIBlueprint('articles', __name__, tag='Article Management')
bp = Blueprint('articles', __name__)

def get_articles_db_connection():
    """
    Get a connection to the Articles PostgreSQL database.
    """
    db_config = {
        'host': config.Config.POSTGRESQL_HOST,
        'database': 'agwater',
        'user': config.Config.POSTGRESQL_USER,
        'password': config.Config.POSTGRESQL_PASSWORD,
        'port': config.Config.POSTGRESQL_PORT
    }
    try:
        conn = psycopg2.connect(**db_config)
        return conn
    except psycopg2.Error as e:
        globals.articles_logger.error(f"Database connection error: {str(e)}")
        return None


# Keep track of all of the API routes defined in this file that we want users
# to be able to access without valid API keys and authorized domains.  This list
# will be used in the app.py file to check if the requested route is authorized.
authorized_routes = []

authorized_routes.append('/articles/list')
@bp.route("/articles/list")
def get_articles_list_route():
    globals.articles_logger.info("Fetching article list")
    try:
        articles = get_articles()
        return {'success': True, 'articles': articles}
    except Exception as e:
        globals.articles_logger.error(f"Error fetching article list: {e}")
        return {'success': False, 'message': f"Error fetching article list: {str(e)}"}, 500

authorized_routes.append('/ArticleSites')
@bp.route("/ArticleSites")
def get_sites_route():
    return get_sites()

authorized_routes.append('/ArticleAuthors')
@bp.route("/ArticleAuthors")
def get_authors_route():
    return get_authors()

authorized_routes.append('/UpdateArticles')
@bp.route("/UpdateArticles")
def update_articles_route():   # not correct
    articles = request.args.get('articles', '')
    return update_articles(articles)

authorized_routes.append('/articles/search')
@bp.route("/articles/search")
def search_articles_route():
    # The user can provide multiple keywords and authors separated by commas to search for
    # If no keywords or authors are provided, the function will return all articles without any filtering.
    keywords = request.args.get('keywords', None)
    # If keywords are provided, split them into a list and strip any extra whitespace
    if keywords:
        keywords = [kw.strip() for kw in keywords.split(',') if kw.strip()]
    authors = request.args.get('authors', None)
    # If authors are provided, split them into a list and strip any extra whitespace
    if authors:
        authors = [author.strip() for author in authors.split(',') if author.strip()]

    globals.articles_logger.info(f"search_articles_route: Searching articles with keywords: {keywords} and authors: {authors}")
    #results  = search_articles(keywords, authors)
    
    # Use the get_articles, get_factsheets, and get_tools functions to perform the search
    # for all of the relevant articles, factsheets, and tools based on the provided keywords and authors.
    # IMPORTANT: The authors parameter is really only applicable to articles, not factsheets or tools.
    found_articles = get_articles(keywords=keywords, authors=authors)
    #found_factsheets = []  #get_factsheets(keywords)
    #found_tools = []      #get_tools(keywords)
    
    return { 'success': True, 'results': found_articles } if found_articles else {'success': False, 'message': 'No articles found.'}

authorized_routes.append('/SearchResources')
@bp.route("/SearchResources")
def search_resources_route():
    search_str = request.args.get('keywords', '').lower()

    globals.articles_logger.info(f"search_resources_route: Searching resources with keywords: {search_str}")
    results  = search_resources(search_str)
    return { 'success': True, 'results': results } if results else {'success': False, 'message': 'No articles found.'}

@bp.route("/articles/submit", methods=["POST"])
def submit_article_route():
    article_data = request.get_json()
    if not article_data:
        return {'success': False, 'message': 'No article data provided.'}, 400
    try:
        conn = get_articles_db_connection()
        if conn is None:
            return {'success': False, 'message': 'Database connection error'}, 500
        
        cursor = conn.cursor()
        
        # Create table if it doesn't exist
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS articles (
                id SERIAL PRIMARY KEY,
                title TEXT,
                subtitle TEXT,
                lead_author TEXT,
                additional_authors TEXT,
                avatar TEXT,
                lead_site TEXT,
                additional_sites TEXT,
                pub_date DATE,
                url TEXT,
                cover_image TEXT,
                abstract TEXT,
                body_html TEXT,
                tags TEXT,
                validated INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Assuming article_data is a dict with keys matching the Articles table columns
        columns = ', '.join(article_data.keys())
        placeholders = ', '.join(['%s'] * len(article_data))
        values = tuple(article_data.values())

        globals.articles_logger.info(f"INSERT INTO articles ({columns}) VALUES ({placeholders})")
        globals.articles_logger.info(f"Values: {values}")
        
        cursor.execute(f"INSERT INTO articles ({columns}) VALUES ({placeholders})", values)
        conn.commit()
        
        return {'success': True, 'message': 'Article submitted successfully.'}
        
    except psycopg2.Error as e:
        globals.articles_logger.error(f"PostgreSQL error: {str(e)}")
        if conn:
            conn.rollback()
        return {'success': False, 'message': f'Article submission failed: {str(e)}'}, 500
    except Exception as e:
        globals.articles_logger.error(f"Error submitting article: {str(e)}")
        if conn:
            conn.rollback()
        return {'success': False, 'message': f'Article submission failed: {str(e)}'}, 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()
