from flask import current_app
import os
import json
import xml.etree.ElementTree as ET
#from utils.helpers import sort_list_of_dicts
import globals
import config

import PyPDF2 as pypdf
import psycopg2
from psycopg2.extras import RealDictCursor

JSON_FILE_PATH = 'D:\\Websites\\AgWaterAPI\\services\\articles.json'

def get_articleInfo(info_type):
    globals.articles_logger.info(f" - get_articleInfo: Fetching article info of type: {info_type}")
    if info_type not in ['articles', 'sites', 'authors']:
        return json.dumps({'error': 'Invalid article type'})
    
    # Search the config for an override path to find the articles.json file
    path = current_app.config.get('ARTICLES_JSON_PATH', JSON_FILE_PATH)
    #globals.articles_logger.info(f" - get_articleInfo: Using path: {path}")
    info=None
    if not os.path.exists(path):
        globals.articles_logger.info(" - get_articleInfo: articles.json file not found")
        return json.dumps({'error': 'articles.json not found'})
    
    with open(path, 'r', encoding="utf-8") as f:
        data = json.load(f)
        info = data.get(info_type, [])
    
    if not info:
        globals.articles_logger.info(f" - get_articleInfo: No {info_type} found in JSON")
        return json.dumps({'error': f'No {info_type} found'})
    
    globals.articles_logger.info(f" - get_articleInfo: Retrieved {len(info)} {info_type}")
    return info

#def get_articles():
#    articles = get_articleInfo('articles')

    # Sort articles by pub_date
#    articles = sort_list_of_dicts(articles, key="pub_date")
#    return json.dumps(articles)

def get_sites():
    globals.articles_logger.info(" - get_sites: Fetching article sites")
    articles = get_articleInfo('sites')
    globals.articles_logger.info(f" - get_sites: Retrieved {len(articles)} sites")
    return json.dumps(articles)

def get_authors():
    globals.articles_logger.info(" - get_authors: Fetching article authors")
    articles = get_articleInfo('authors')
    globals.articles_logger.info(f" - get_authors: Retrieved {len(articles)} authors")
    return json.dumps(articles)


def search_articles(keywords):
    globals.articles_logger.info(f" - search_articles: Searching articles with keywords: {keywords}")
    articles = get_articleInfo('articles')
    matching_articles = []

    search_strs = keywords.lower().split()

    # iterate through articles json and check if any of the search strings are in the title, abstract, tags, authors, sites or body_html
    for article in articles:
        title = article.get('title', '').lower()
        abstract = article.get('abstract', '').lower()
        tags = [tag.lower() for tag in article.get('tags', [])]
        authors = [article.get('lead_author', '').lower()] + [a.lower() for a in article.get('additional_authors', [])]
        sites = [article.get('lead_site', '').lower()] + [s.lower() for s in article.get('additional_sites', [])]
        body_html = article.get('body_html', '').lower()

        if any(search_str in title for search_str in search_strs) or \
           any(search_str in abstract for search_str in search_strs) or \
           any(search_str in tag for tag in tags for search_str in search_strs) or \
           any(search_str in author for author in authors for search_str in search_strs) or \
           any(search_str in site for site in sites for search_str in search_strs) or \
           any(search_str in body_html for search_str in search_strs):
            #matching_articles.append(article['title'])
            matching_articles.append(article)

    return {'articles': matching_articles}

def search_resources(keywords):
    # this function scans filenames in the resources directory for keywords
    #resources_path = 'D:\\AgWater-RAG-LLM\\source_materials'
    resources_path = current_app.config.get('RESOURCES_PATH', 'D:\\AgWater-RAG-LLM\\uploads_backup')
    globals.articles_logger.info(f" - search_resources: Searching resources in {resources_path} with keywords: {keywords}")
    if not os.path.exists(resources_path):
        globals.articles_logger.info(" - search_resources: Resources directory not found")
        return json.dumps({'error': 'Resources directory not found'})
    matching_files = []
    search_strs = keywords.lower().split()

    # iterate through PDF files in this folder, opening each file
    # and calling extract_text_from_pdf to extract the text

    for file in os.listdir(resources_path):
        file_path = os.path.join(resources_path, file)
        if not os.path.isfile(file_path):
            continue  # Skip directories or non-file items
        if file.lower().endswith('.pdf'):
            # Check if any of the search strings are in the filename
            # If so, add the file to the matching_files list
            if any(search_str in file.lower() for search_str in search_strs):
                matching_files.append(file)

            # If not, extract the text from the PDF and check if any of the search strings are in the text
            elif any(search_str in extract_text_from_pdf(file_path).lower() for search_str in search_strs):
                matching_files.append(file)

    if not matching_files:
        globals.articles_logger.info(" - search_resources: No matching resources found")
        return json.dumps({'error': 'No matching resources found'})
    
    globals.articles_logger.info(f" - search_resources: Found {len(matching_files)} matching resources")
    return json.dumps({'matching_files': matching_files})


def extract_text_from_pdf(file_path):
    text = ""
    with open(file_path, "rb") as file:
        reader = pypdf.PdfReader(file)
        for page in reader.pages:
            text += page.extract_text() + "\n"
    return text


def extract_metadata_from_pdf(file_path):
    text = ""
    with open(file_path, "rb") as file:
        reader = pypdf.PdfReader(file)

        metadata = reader.metadata
        return metadata
        #print(f"Author: {metadata.author}")
        #print(f"Title: {metadata.title}")
        #print(f"Creation Date: {metadata.creation_date}")

def update_articles(articles):

    articles = get_articleInfo('articles')
    sites = get_articleInfo('sites')
    authors = get_articleInfo('authors')
    return json.dumps(articles)


def get_articles(keywords: list[str] = None, authors: list[str] = None):
    """
    This function connects to the PostgreSQL database and retrieves the list of articles.
    Optional filtering and sorting can be applied depending on the parameters provided via
    the API endpoint.

    Arguments:
        keywords (list[str], optional): A list of keywords to search for in the article title, abstract, and body_html. If not provided, no keyword filtering is applied.
        authors (list[str], optional): A list of authors to search for in the lead_author and additional_authors fields. If not provided, no author filtering is applied.

    Returns:
        articles (list[dict]): A list of articles retrieved from the database. Each article is represented as a dictionary
                                and contains fields such as id, tags, validated, title, subtitle, lead_author, additional_authors,
                                avatar, lead_site, additional_sites, pub_date, url, cover_image, abstract, body_html.

    Example:
        articles = get_articles(keywords=['water', 'agriculture'], authors=['John Doe', 'Jane Smith'])
    """
    # PostgreSQL connection parameters
    db_config = {
        'host': config.Config.POSTGRESQL_HOST,
        'database': 'agwater',
        'user': config.Config.POSTGRESQL_USER,
        'password': config.Config.POSTGRESQL_PASSWORD,
        'port': config.Config.POSTGRESQL_PORT
    }

    try:
        conn = psycopg2.connect(**db_config)
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        
        # If no filters provided for the keywords and authors, retrieve all articles
        if keywords is None and authors is None:
            cursor.execute("""
                SELECT id, tags, validated, title, subtitle, lead_author, additional_authors, avatar, 
                    lead_site, additional_sites, pub_date, url, cover_image, abstract, body_html
                FROM articles
                WHERE validated = 1
                ORDER BY pub_date DESC
            """)
        else:

            # Store the filter conditions and values that we will use in the SQL query
            filter_fields = []
            filter_values = []

            # Keywords are searched in the article title, abstract, and body_html for any matches
            if keywords:
                keywords = [kw.lower() for kw in keywords]
                keyword_clauses = []
                for keyword in keywords:
                    keyword_clauses.append("(LOWER(title) LIKE %s OR LOWER(abstract) LIKE %s OR LOWER(body_html) LIKE %s)")
                    like_pattern = f"%{keyword}%"
                    filter_values.extend([like_pattern, like_pattern, like_pattern])
                filter_fields.append("(" + " OR ".join(keyword_clauses) + ")")
            
            # Authors are searched in the lead_author and additional_authors fields for any matches
            if authors:
                authors = [author.lower() for author in authors]
                author_clauses = []
                for author in authors:
                    author_clauses.append("(LOWER(lead_author) LIKE %s OR LOWER(additional_authors::text) LIKE %s)")
                    like_pattern = f"%{author}%"
                    filter_values.extend([like_pattern, like_pattern])
                filter_fields.append("(" + " OR ".join(author_clauses) + ")")

            # Combine all filter conditions using AND
            where_clause = " AND ".join(filter_fields)

            # Execute the SQL query with the constructed WHERE clause and filter values
            # cursor.execute(f"""
            #     SELECT id, tags, validated, title, subtitle, lead_author, additional_authors, avatar, 
            #         lead_site, additional_sites, pub_date, url, cover_image, abstract, body_html
            #     FROM articles
            #     WHERE validated = 1
            #     ORDER BY pub_date DESC
            # """)
            query = f"""
                SELECT id, tags, validated, title, subtitle, lead_author, additional_authors, avatar, 
                    lead_site, additional_sites, pub_date, url, cover_image, abstract, body_html
                FROM articles
                WHERE validated = 1 AND {where_clause}
                ORDER BY pub_date DESC
            """
            globals.articles_logger.info(f"get_articles: Executing query: {query} with values: {filter_values}")
            cursor.execute(query, filter_values)
        
        rows = cursor.fetchall()
        articles = []
                
        for row in rows:
            article = dict(row)
            # Convert JSON fields back to Python objects
            for field in ['tags', 'additional_authors', 'additional_sites']:
                if article[field]:
                    try:
                        article[field] = json.loads(article[field])
                    except Exception:
                        article[field] = []
                else:
                    article[field] = []
            articles.append(article)
        
        return articles
        
    except psycopg2.Error as e:
        print(f"PostgreSQL error: {e}")
        return []
    except Exception as e:
        print(f"Error: {e}")
        return []
    finally:
        if cursor:
            cursor.close()


def get_factsheets(keywords: list[str] = None):
    # Placeholder function for retrieving factsheets
    return []

def get_tools(keywords: list[str] = None):
    # Placeholder function for retrieving tools
    return []


if __name__ == "__main__":
    # Example usage
    print(get_articles())
    # print(get_sites())
    # print(get_authors())
    # print(search_articles("water"))
    # print(search_resources("water"))
    # print(extract_text_from_pdf("path_to_pdf.pdf"))
    # print(extract_metadata_from_pdf("path_to_pdf.pdf"))