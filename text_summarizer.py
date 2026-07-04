import nltk
import numpy as np
import networkx as nx
from nltk.corpus import stopwords
from nltk.tokenize import sent_tokenize, word_tokenize
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import string
import re
import requests
from bs4 import BeautifulSoup

class TextSummarizer:
    def __init__(self):
        # Download required NLTK resources with better error handling
        self.download_nltk_resources()
        
        self.stop_words = set(stopwords.words('english')) if 'stopwords' in nltk.data.find('corpora') else set()
        self.punctuation = set(string.punctuation)
    
    def download_nltk_resources(self):
        """Download required NLTK resources with robust error handling"""
        resources = [
            'punkt', 'stopwords', 'averaged_perceptron_tagger', 'wordnet'
        ]
        
        for resource in resources:
            try:
                nltk.download(resource, quiet=True)
            except Exception as e:
                print(f"Warning: Could not download {resource}: {e}")
                # Continue without the resource

    def extract_text_from_url(self, url):
        """Extract text content from a URL with enhanced error handling"""
        try:
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
            }
            
            # Add timeout and better error handling
            response = requests.get(url, headers=headers, timeout=15)
            response.raise_for_status()
            
            # Check if content is HTML
            content_type = response.headers.get('content-type', '').lower()
            if 'text/html' not in content_type:
                return f"Error: URL does not contain HTML content. Content type: {content_type}"
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Remove script and style elements
            for element in soup(["script", "style", "nav", "header", "footer"]):
                element.decompose()
            
            # Try to find main content areas
            content_selectors = [
                'article', 
                'main', 
                '.content', 
                '#content', 
                '.article', 
                '.post',
                '.story',
                '.entry-content',
                '.post-content',
                '[role="main"]'
            ]
            
            text = ""
            for selector in content_selectors:
                elements = soup.select(selector)
                if elements:
                    text = ' '.join([elem.get_text() for elem in elements])
                    if len(text) > 100:  # Only use if we got substantial content
                        break
            
            # If no specific content found, use body but exclude common non-content elements
            if not text or len(text) < 100:
                # Remove common non-content elements
                for element in soup.select('.sidebar, .menu, .navigation, .ads, .advertisement'):
                    element.decompose()
                body = soup.find('body')
                if body:
                    text = body.get_text()
            
            # Clean up text
            lines = (line.strip() for line in text.splitlines())
            chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
            text = ' '.join(chunk for chunk in chunks if chunk)
            
            if not text or len(text) < 50:
                return "Error: No readable text content found on the webpage. The page might require JavaScript or have restricted access."
            
            return text
            
        except requests.exceptions.RequestException as e:
            return f"Error fetching URL: {str(e)}"
        except Exception as e:
            return f"Error processing URL: {str(e)}"
    
    def clean_text(self, text):
        """Clean and preprocess text"""
        # Remove extra whitespace
        text = re.sub(r'\s+', ' ', text)
        # Remove special characters but keep basic punctuation
        text = re.sub(r'[^\w\s.,!?;:]', '', text)
        return text.strip()
    
    def preprocess_text(self, text):
        """Clean and preprocess the input text"""
        text = self.clean_text(text)
        
        try:
            # Tokenize into sentences
            sentences = sent_tokenize(text)
        except Exception as e:
            # Fallback: simple sentence splitting if tokenizer fails
            sentences = [s.strip() for s in re.split(r'[.!?]+', text) if s.strip()]
        
        # Clean sentences for processing
        clean_sentences = []
        for sentence in sentences:
            try:
                # Remove punctuation and convert to lowercase
                words = word_tokenize(sentence)
                clean_words = [word.lower() for word in words 
                              if word.lower() not in self.stop_words 
                              and word not in self.punctuation]
                clean_sentence = ' '.join(clean_words)
                if clean_sentence.strip():  # Only add non-empty sentences
                    clean_sentences.append(clean_sentence)
            except Exception as e:
                # Fallback: simple word splitting
                words = sentence.lower().split()
                clean_words = [word for word in words 
                              if word not in self.stop_words 
                              and word not in self.punctuation]
                clean_sentence = ' '.join(clean_words)
                if clean_sentence.strip():
                    clean_sentences.append(clean_sentence)
        
        return sentences, clean_sentences
    
    def calculate_sentence_scores(self, clean_sentences):
        """Calculate importance scores for each sentence using TF-IDF and graph-based ranking"""
        if not clean_sentences:
            return {}
        
        if len(clean_sentences) == 1:
            return {0: 1.0}
        
        # Create TF-IDF matrix
        vectorizer = TfidfVectorizer()
        try:
            tfidf_matrix = vectorizer.fit_transform(clean_sentences)
        except ValueError:
            # Handle case where there's not enough vocabulary
            return {i: 1.0 for i in range(len(clean_sentences))}
        
        # Calculate cosine similarity between sentences
        similarity_matrix = cosine_similarity(tfidf_matrix, tfidf_matrix)
        
        # Build graph where sentences are nodes and similarities are edges
        graph = nx.from_numpy_array(similarity_matrix)
        
        # Use PageRank algorithm to rank sentences
        try:
            scores = nx.pagerank(graph)
        except:
            # Fallback to uniform scores if PageRank fails
            scores = {i: 1.0 for i in range(len(clean_sentences))}
        
        return scores
    
    def summarize(self, text, num_sentences=3):
        """
        Generate summary of the input text
        
        Args:
            text (str): Input text to summarize
            num_sentences (int): Number of sentences in the summary
        
        Returns:
            str: Generated summary
        """
        if not text or not text.strip():
            return "No text provided for summarization."
        
        # Preprocess text
        original_sentences, clean_sentences = self.preprocess_text(text)
        
        if not original_sentences:
            return "No valid sentences found in the text."
        
        if len(original_sentences) <= num_sentences:
            return text  # Return original text if it's already short
        
        # Calculate sentence scores
        sentence_scores = self.calculate_sentence_scores(clean_sentences)
        
        if not sentence_scores:
            # Fallback: return first few sentences
            return ' '.join(original_sentences[:num_sentences])
        
        # Rank sentences by score
        ranked_sentences = sorted(
            ((sentence_scores[i], i, original_sentences[i]) 
             for i in range(len(original_sentences))), 
            reverse=True
        )
        
        # Select top sentences
        top_sentences = sorted(ranked_sentences[:num_sentences], key=lambda x: x[1])
        
        # Combine selected sentences into summary
        summary = ' '.join([sentence for _, _, sentence in top_sentences])
        
        return summary

    def summarize_url(self, url, num_sentences=3):
        """
        Summarize content from a URL
        """
        # Extract text from URL
        text = self.extract_text_from_url(url)
        
        # Check if there was an error
        if text.startswith("Error:"):
            return text
        
        # Generate summary
        summary = self.summarize(text, num_sentences)
        return summary

# Create the summarizer instance
summarizer = TextSummarizer()

if __name__ == '__main__':
    # Test the summarizer
    test_text = "Artificial intelligence is transforming the world. Machine learning algorithms can now recognize patterns in data. Natural language processing enables computers to understand human language. These technologies are creating new opportunities across industries."
    print("Test Summary:", summarizer.summarize(test_text))