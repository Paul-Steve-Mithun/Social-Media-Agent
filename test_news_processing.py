#!/usr/bin/env python3
"""
Test script to demonstrate news processing and deduplication functionality.
This script simulates the news data you provided and shows how the processing works.
"""

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), 'backend'))

from news_processor import NewsProcessor

def test_news_processing():
    """Test the news processing with the provided Nvidia news data."""
    
    # Sample news data (similar to what you received)
    sample_articles = [
        {
            "title": "Nvidia to invest $100 billion in OpenAI to help expand computing power",
            "description": "Chipmaker Nvidia's massive investment in OpenAI signals a significant commitment to bolstering the infrastructure necessary for advanced AI technologies. By adding at least 10 gigawatts of AI data centers, this partnership aims to enhance the computational capabilities that support products like ChatGPT, potentially accelerating innovation in the AI sector.",
            "source": "The Mercury News",
            "url": "https://example.com/mercury-news"
        },
        {
            "title": "Nvidia to invest $100 billion in OpenAI to help expand computing power",
            "description": "The announcement of Nvidia's $100 billion investment reflects the growing demand for AI processing power and the race among tech giants to lead in this space. This partnership is likely to facilitate advancements in AI models and applications, providing the necessary resources for further development and deployment of sophisticated AI solutions.",
            "source": "Reading Eagle",
            "url": "https://example.com/reading-eagle"
        },
        {
            "title": "Nvidia to invest $100 billion in OpenAI to help expand computing power",
            "description": "With this substantial investment, Nvidia aims to strengthen its position as a key player in the AI hardware market while supporting OpenAI's objectives in developing cutting-edge AI technologies. The addition of 10 gigawatts of data center capacity could significantly enhance the efficiency and speed of AI computations, leading to breakthroughs in various fields.",
            "source": "Norfolk Virginian-Pilot",
            "url": "https://example.com/norfolk-pilot"
        },
        {
            "title": "Nvidia to invest $100 billion in OpenAI to help expand computing power",
            "description": "This strategic investment underscores Nvidia's recognition of the critical role that robust computing resources play in AI advancements. By boosting OpenAI's computing infrastructure, Nvidia is not only facilitating the evolution of AI but also positioning itself to benefit from the growth of AI-driven applications across industries.",
            "source": "Boulder Daily Camera",
            "url": "https://example.com/boulder-camera"
        },
        {
            "title": "Nvidia to invest $100 billion in OpenAI to help expand computing power",
            "description": "Nvidia's financial commitment to OpenAI is indicative of the increasing collaboration between hardware providers and AI developers to meet the escalating needs of AI research and deployment. The initiative is expected to pave the way for more powerful AI models, which could have far-reaching implications for both technology and society.",
            "source": "St. Paul Pioneer Press",
            "url": "https://example.com/pioneer-press"
        }
    ]
    
    print("🔍 Testing News Processing and Deduplication")
    print("=" * 50)
    
    # Initialize processor
    processor = NewsProcessor()
    
    print(f"\n📰 Original Articles: {len(sample_articles)}")
    for i, article in enumerate(sample_articles, 1):
        print(f"{i}. {article['title'][:60]}...")
        print(f"   Source: {article['source']}")
        print()
    
    # Test deduplication
    print("\n🔄 Processing with Deduplication...")
    processed_articles = processor.process_news_articles(
        sample_articles, 
        deduplicate=True, 
        group_similar=True
    )
    
    print(f"\n✅ Processed Articles: {len(processed_articles)}")
    for i, article in enumerate(processed_articles, 1):
        print(f"{i}. {article['title'][:60]}...")
        print(f"   Source: {article['source']}")
        if 'similar_articles_count' in article:
            print(f"   Similar articles: {article['similar_articles_count']}")
        if 'similar_sources' in article:
            print(f"   Other sources: {', '.join(article['similar_sources'])}")
        print()
    
    # Extract insights
    print("\n📊 News Analysis Insights:")
    insights = processor.extract_key_insights(processed_articles)
    
    print(f"• Total articles processed: {insights['total_articles']}")
    print(f"• Unique sources: {insights['unique_sources']}")
    print(f"• Duplicates found: {'Yes' if insights['has_duplicates'] else 'No'}")
    
    if insights['source_distribution']:
        print(f"\n📈 Source Distribution:")
        for source, count in sorted(insights['source_distribution'].items(), key=lambda x: x[1], reverse=True):
            print(f"  • {source}: {count} articles")
    
    if insights['top_keywords']:
        print(f"\n🔑 Top Keywords:")
        for keyword in insights['top_keywords'][:5]:
            print(f"  • {keyword['word']}: {keyword['count']} mentions")
    
    print(f"\n🎯 Summary:")
    print(f"   Original: {len(sample_articles)} articles")
    print(f"   After processing: {len(processed_articles)} unique articles")
    print(f"   Reduction: {len(sample_articles) - len(processed_articles)} duplicates removed")
    print(f"   Efficiency: {((len(sample_articles) - len(processed_articles)) / len(sample_articles) * 100):.1f}% reduction")

if __name__ == "__main__":
    test_news_processing()
