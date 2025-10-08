#!/usr/bin/env python3
"""
Visualize vector embeddings in 3D space using UMAP dimensionality reduction.
This helps debug similarity search and see how documents cluster.
"""

import asyncio
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import psycopg
from sklearn.decomposition import PCA
from umap import UMAP
import json
from app.config import get_settings
from langchain_ollama import OllamaEmbeddings

settings = get_settings()

async def fetch_embeddings_from_db(limit=500):
    """Fetch embeddings and metadata from PostgreSQL"""
    print(f"Fetching up to {limit} embeddings from database...")
    
    # Connect to database
    conn = psycopg.connect(
        host=settings.POSTGRES_HOST,
        port=settings.POSTGRES_PORT,
        user=settings.POSTGRES_USER,
        password=settings.POSTGRES_PASSWORD,
        dbname=settings.POSTGRES_DB
    )
    
    cursor = conn.cursor()
    
    # Fetch embeddings with metadata
    cursor.execute(f"""
        SELECT 
            embedding::text,
            document,
            cmetadata
        FROM langchain_pg_embedding
        ORDER BY RANDOM()
        LIMIT {limit}
    """)
    
    rows = cursor.fetchall()
    cursor.close()
    conn.close()
    
    print(f" Fetched {len(rows)} embeddings")
    
    # Parse embeddings and metadata
    embeddings = []
    texts = []
    pages = []
    doc_ids = []
    
    for row in rows:
        # Parse embedding vector from PostgreSQL format [1,2,3,...] to numpy array
        embedding_str = row[0].strip('[]')
        embedding = np.array([float(x) for x in embedding_str.split(',')])
        embeddings.append(embedding)
        
        # Get text preview
        text = row[1][:100]  # First 100 chars
        texts.append(text)
        
        # Get metadata
        metadata = row[2]
        pages.append(metadata.get('page', 0))
        doc_ids.append(metadata.get('document_id', 'unknown'))
    
    return np.array(embeddings), texts, pages, doc_ids


async def get_query_embedding(query_text):
    """Generate embedding for a test query"""
    print(f"Generating embedding for query: '{query_text}'")
    
    embeddings_model = OllamaEmbeddings(
        model=settings.EMBEDDING_MODEL,
        base_url=settings.OLLAMA_BASE_URL
    )
    
    # Generate embedding synchronously
    loop = asyncio.get_event_loop()
    embedding = await loop.run_in_executor(
        None,
        embeddings_model.embed_query,
        query_text
    )
    
    return np.array(embedding)


def reduce_dimensions(embeddings, n_components=3, method='umap'):
    """Reduce high-dimensional embeddings to 3D using UMAP or PCA"""
    print(f"Reducing {embeddings.shape[1]}D embeddings to 3D using {method.upper()}...")
    
    if method == 'umap':
        # UMAP is better at preserving local structure
        reducer = UMAP(
            n_components=n_components,
            n_neighbors=15,
            min_dist=0.1,
            metric='cosine',
            random_state=42
        )
    else:
        # PCA is faster but less sophisticated
        reducer = PCA(n_components=n_components, random_state=42)
    
    reduced = reducer.fit_transform(embeddings)
    print(f"Reduced to shape: {reduced.shape}")
    
    return reduced, reducer


def create_3d_plot(reduced_embeddings, texts, pages, query_reduced=None, query_text=None):
    """Create interactive 3D scatter plot using Plotly"""
    print("Creating 3D visualization...")
    
    # Create hover text with page numbers and text previews
    hover_texts = [
        f"Page {page}<br>{text[:80]}..." 
        for page, text in zip(pages, texts)
    ]
    
    # Create color scale based on page numbers
    colors = pages
    
    fig = go.Figure()
    
    # Add document embeddings
    fig.add_trace(go.Scatter3d(
        x=reduced_embeddings[:, 0],
        y=reduced_embeddings[:, 1],
        z=reduced_embeddings[:, 2],
        mode='markers',
        name='Document Chunks',
        marker=dict(
            size=4,
            color=colors,
            colorscale='Viridis',
            showscale=True,
            colorbar=dict(title="Page Number"),
            opacity=0.7
        ),
        text=hover_texts,
        hovertemplate='<b>%{text}</b><extra></extra>'
    ))
    
    # Add query embedding if provided
    if query_reduced is not None:
        fig.add_trace(go.Scatter3d(
            x=[query_reduced[0]],
            y=[query_reduced[1]],
            z=[query_reduced[2]],
            mode='markers',
            name=f'Query: "{query_text}"',
            marker=dict(
                size=15,
                color='red',
                symbol='diamond',
                line=dict(color='white', width=2)
            ),
            hovertemplate=f'<b>Query:</b> {query_text}<extra></extra>'
        ))
    
    # Update layout
    fig.update_layout(
        title=dict(
            text='3D Visualization of Document Embeddings<br><sub>C++ Concurrency in Action Book</sub>',
            x=0.5,
            xanchor='center'
        ),
        scene=dict(
            xaxis_title='UMAP Dimension 1',
            yaxis_title='UMAP Dimension 2',
            zaxis_title='UMAP Dimension 3',
            camera=dict(
                eye=dict(x=1.5, y=1.5, z=1.5)
            )
        ),
        showlegend=True,
        width=1200,
        height=800,
        hovermode='closest'
    )
    
    return fig


async def main():
    """Main function to visualize embeddings"""
    print("=" * 70)
    print("VECTOR EMBEDDING VISUALIZER")
    print("=" * 70)
    
    # Fetch document embeddings
    embeddings, texts, pages, doc_ids = await fetch_embeddings_from_db(limit=500)
    
    print(f"\nEmbedding Statistics:")
    print(f"  - Total embeddings: {len(embeddings)}")
    print(f"  - Embedding dimension: {embeddings.shape[1]}")
    print(f"  - Page range: {min(pages)} to {max(pages)}")
    
    # Optional: Generate query embedding for comparison
    test_query = "What is C++ concurrency?"
    print(f"\nGenerating test query embedding...")
    query_embedding = await get_query_embedding(test_query)
    
    # Combine for joint dimensionality reduction
    all_embeddings = np.vstack([embeddings, query_embedding.reshape(1, -1)])
    
    # Reduce dimensions
    reduced_all, reducer = reduce_dimensions(all_embeddings, method='umap')
    
    # Split back into documents and query
    reduced_docs = reduced_all[:-1]
    reduced_query = reduced_all[-1]
    
    # Calculate distances from query to all documents
    distances = np.linalg.norm(reduced_docs - reduced_query, axis=1)
    closest_indices = np.argsort(distances)[:5]
    
    print(f"\nClosest documents to query '{test_query}':")
    for i, idx in enumerate(closest_indices, 1):
        print(f"  {i}. Page {pages[idx]}: {texts[idx][:80]}...")
        print(f"     Distance: {distances[idx]:.4f}")
    
    # Create visualization
    fig = create_3d_plot(
        reduced_docs,
        texts,
        pages,
        query_reduced=reduced_query,
        query_text=test_query
    )
    
    # Save as interactive HTML
    output_file = "/Users/dhushyanthhm/Documents/Sep-2025/Nihar Anna/BookRag/embeddings_visualization.html"
    fig.write_html(output_file)
    
    print(f"\nVisualization saved to:")
    print(f"   {output_file}")
    print(f"\n💡 Open this file in your browser to interact with the 3D plot!")
    print(f"   You can rotate, zoom, and hover over points for details.")
    print("=" * 70)


if __name__ == "__main__":
    asyncio.run(main())

