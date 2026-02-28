import React, { useState, useEffect } from 'react';
import { Search, Filter, TrendingUp, Users, Hash, ExternalLink, ChevronDown, ChevronUp } from 'lucide-react';
import axios from 'axios';

const NewsDisplay = () => {
  const [searchQuery, setSearchQuery] = useState('');
  const [newsData, setNewsData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [showInsights, setShowInsights] = useState(false);
  const [filters, setFilters] = useState({
    deduplicate: true,
    groupSimilar: true,
    maxResults: 5,
    minTier: 0
  });

  const searchNews = async () => {
    if (!searchQuery.trim()) return;
    
    setLoading(true);
    setError(null);
    
    try {
      const response = await axios.get('/news/search', {
        params: {
          query: searchQuery,
          max_results: filters.maxResults,
          deduplicate: filters.deduplicate,
          group_similar: filters.groupSimilar,
          min_tier: filters.minTier
        }
      });
      
      setNewsData(response.data.data);
    } catch (err) {
      setError('Failed to fetch news. Please try again.');
      console.error('News search error:', err);
    } finally {
      setLoading(false);
    }
  };

  const getSourceIcon = (source) => {
    const sourceLower = source.toLowerCase();
    if (sourceLower.includes('reuters') || sourceLower.includes('ap news')) return '📰';
    if (sourceLower.includes('bbc') || sourceLower.includes('cnn')) return '📺';
    if (sourceLower.includes('techcrunch') || sourceLower.includes('the verge')) return '💻';
    if (sourceLower.includes('bloomberg') || sourceLower.includes('forbes')) return '💼';
    return '📄';
  };

  const formatTimestamp = (timestamp) => {
    if (!timestamp) return '';
    const date = new Date(timestamp);
    const istDate = new Date(date.getTime() + (5.5 * 60 * 60 * 1000)); // Convert to IST
    return istDate.toLocaleString('en-IN', {
      timeZone: 'Asia/Kolkata',
      year: 'numeric',
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit'
    });
  };

  return (
    <div className="bg-[#121318]/90 border border-[#1D2027] rounded-2xl p-6 text-gray-100">
      <div className="mb-6">
        <h2 className="text-2xl font-bold text-gray-100 mb-4 flex items-center">
          <TrendingUp className="mr-2 text-[#79DB79]" />
          News Search & Analysis
        </h2>
        
        {/* Search Bar */}
        <div className="flex gap-2 mb-4">
          <div className="flex-1 relative">
            <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 text-gray-500" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              onKeyPress={(e) => e.key === 'Enter' && searchNews()}
              placeholder="Search for news topics..."
              className="w-full pl-10 pr-4 py-2 border border-[#1D2027] rounded-lg bg-[#0B0C14] placeholder-gray-500 text-gray-100 focus:outline-none focus:ring-2 focus:ring-[#79DB79]/30 focus:border-[#79DB79]"
            />
          </div>
          <button
            onClick={searchNews}
            disabled={loading || !searchQuery.trim()}
            className="px-6 py-2 bg-[#79DB79] text-[#0B0C14] rounded-lg hover:bg-[#6ad26a] disabled:opacity-50 disabled:cursor-not-allowed flex items-center"
          >
            {loading ? 'Searching...' : 'Search'}
          </button>
        </div>

        {/* Filters */}
        <div className="flex items-center gap-4 mb-4 flex-wrap">
          <div className="flex items-center">
            <input
              type="checkbox"
              id="deduplicate"
              checked={filters.deduplicate}
              onChange={(e) => setFilters({...filters, deduplicate: e.target.checked})}
              className="mr-2 accent-[#79DB79]"
            />
            <label htmlFor="deduplicate" className="text-sm text-gray-300">
              Remove duplicates
            </label>
          </div>
          <div className="flex items-center">
            <input
              type="checkbox"
              id="groupSimilar"
              checked={filters.groupSimilar}
              onChange={(e) => setFilters({...filters, groupSimilar: e.target.checked})}
              className="mr-2 accent-[#79DB79]"
            />
            <label htmlFor="groupSimilar" className="text-sm text-gray-300">
              Group similar articles
            </label>
          </div>
          <div className="flex items-center">
            <label htmlFor="maxResults" className="text-sm text-gray-300 mr-2">
              Max results:
            </label>
            <select
              id="maxResults"
              value={filters.maxResults}
              onChange={(e) => setFilters({...filters, maxResults: parseInt(e.target.value)})}
              className="border border-[#1D2027] rounded px-2 py-1 text-sm bg-[#0B0C14] text-gray-100 focus:outline-none focus:border-[#79DB79]"
            >
              <option value={5}>5</option>
              <option value={10}>10</option>
              <option value={15}>15</option>
              <option value={20}>20</option>
            </select>
          </div>

          <div className="flex items-center">
            <label htmlFor="minTier" className="text-sm text-gray-300 mr-2">
              Minimum source tier:
            </label>
            <select
              id="minTier"
              value={filters.minTier}
              onChange={(e) => setFilters({...filters, minTier: parseInt(e.target.value)})}
              className="border border-[#1D2027] rounded px-2 py-1 text-sm bg-[#0B0C14] text-gray-100 focus:outline-none focus:border-[#79DB79]"
            >
              <option value={0}>All (0)</option>
              <option value={1}>Tier ≥ 1</option>
              <option value={2}>Tier ≥ 2</option>
              <option value={3}>Tier ≥ 3</option>
            </select>
          </div>
        </div>
      </div>

      {/* Error Message */}
      {error && (
        <div className="bg-red-900/20 border border-red-900/40 text-red-300 px-4 py-3 rounded mb-4">
          {error}
        </div>
      )}

      {/* News Results */}
      {newsData && (
        <div>
          {/* Insights Toggle */}
          <div className="mb-4">
            <button
              onClick={() => setShowInsights(!showInsights)}
              className="inline-flex items-center px-3 py-2 rounded-full bg-[#0F1117] border border-[#1D2027] text-gray-200 hover:bg-[#121318] hover:border-[#283042] transition-colors"
            >
              <Hash className="mr-2 text-[#79DB79]" size={16} />
              <span className="font-medium">{showInsights ? 'Hide Analysis' : 'Show Analysis'}</span>
              {showInsights ? <ChevronUp className="ml-2 text-gray-400" size={16} /> : <ChevronDown className="ml-2 text-gray-400" size={16} />}
            </button>
          </div>

          {/* Insights Panel */}
          {showInsights && newsData.insights && (
            <div className="bg-[#0F1117] border border-[#1D2027] rounded-2xl p-6 mb-6">
              <div className="flex items-center justify-between mb-4">
                <h3 className="font-semibold text-gray-100">News Analysis</h3>
                <div className="text-xs text-gray-500">Tier filter applied in results</div>
              </div>

              {/* KPI Cards */}
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 mb-6">
                <div className="rounded-xl bg-[#121318] border border-[#1D2027] p-4">
                  <div className="text-xs text-gray-400">Total Articles</div>
                  <div className="text-2xl font-bold text-gray-100">{newsData.insights.total_articles}</div>
                </div>
                <div className="rounded-xl bg-[#121318] border border-[#1D2027] p-4">
                  <div className="text-xs text-gray-400">Unique Sources</div>
                  <div className="text-2xl font-bold text-gray-100">{newsData.insights.unique_sources}</div>
                </div>
                <div className="rounded-xl bg-[#121318] border border-[#1D2027] p-4">
                  <div className="text-xs text-gray-400">Duplicates Found</div>
                  <div className={`text-2xl font-bold ${newsData.insights.has_duplicates ? 'text-yellow-300' : 'text-[#79DB79]'}`}>
                    {newsData.insights.has_duplicates ? 'Yes' : 'No'}
                  </div>
                </div>
              </div>

              {/* Top Keywords */}
              {newsData.insights.top_keywords && newsData.insights.top_keywords.length > 0 && (
                <div className="mb-6">
                  <div className="mb-2 text-sm font-medium text-gray-300">Top Keywords</div>
                  <div className="flex flex-wrap gap-2">
                    {newsData.insights.top_keywords.slice(0, 10).map((keyword, index) => (
                      <span
                        key={index}
                        className="inline-flex items-center gap-2 bg-[#121318] border border-[#1D2027] text-gray-200 px-3 py-1 rounded-full text-xs"
                      >
                        <span className="text-gray-300">{keyword.word}</span>
                        <span className="text-[#79DB79] bg-[#0B0C14] border border-[#1D2027] px-1.5 py-0.5 rounded-full">{keyword.count}</span>
                      </span>
                    ))}
                  </div>
                </div>
              )}

              {/* Source Distribution */}
              {newsData.insights.source_distribution && Object.keys(newsData.insights.source_distribution).length > 0 && (
                <div>
                  <div className="mb-2 text-sm font-medium text-gray-300">Source Distribution</div>
                  <div className="divide-y divide-[#1D2027] rounded-xl border border-[#1D2027] bg-[#121318]">
                    {Object.entries(newsData.insights.source_distribution)
                      .sort(([,a], [,b]) => b - a)
                      .slice(0, 8)
                      .map(([source, count]) => (
                        <div key={source} className="flex items-center justify-between px-4 py-3 text-sm">
                          <span className="text-gray-200 truncate pr-2">{source}</span>
                          <span className="ml-2 inline-flex items-center px-2 py-0.5 rounded-full bg-[#0B0C14] border border-[#1D2027] text-gray-300">
                            {count} {count === 1 ? 'article' : 'articles'}
                          </span>
                        </div>
                      ))}
                  </div>
                </div>
              )}
            </div>
          )}

          {/* Articles List */}
          <div className="space-y-4">
            <div className="flex justify-between items-center mb-4">
              <h3 className="text-lg font-semibold text-gray-100">
                News Articles ({newsData.processed_count})
              </h3>
              {newsData.original_count !== newsData.processed_count && (
                <span className="text-sm text-gray-400">
                  Filtered from {newsData.original_count} original articles
                </span>
              )}
            </div>

            {newsData.articles.map((article, index) => (
              <div key={index} className="border border-[#1D2027] rounded-lg p-4 bg-[#0F1117] hover:shadow-md transition-shadow">
                <div className="flex items-start justify-between">
                  <div className="flex-1">
                    <div className="flex items-center mb-2">
                      <span className="text-lg mr-2">{getSourceIcon(article.source)}</span>
                      <span className="text-sm text-gray-300 font-medium">{article.source}</span>
                      {article.similar_articles_count > 0 && (
                        <span className="ml-2 bg-yellow-900/30 text-yellow-300 text-xs px-2 py-1 rounded-full">
                          +{article.similar_articles_count} similar
                        </span>
                      )}
                    </div>
                    
                    <h4 className="text-lg font-semibold text-gray-100 mb-2 leading-tight">
                      {article.title}
                    </h4>
                    
                    {article.description && (
                      <p className="text-gray-300 mb-3 leading-relaxed">
                        {article.description}
                      </p>
                    )}

                    {article.similar_sources && article.similar_sources.length > 1 && (
                      <div className="mb-3">
                        <span className="text-sm text-gray-400">Also reported by: </span>
                        <span className="text-sm text-gray-300">
                          {article.similar_sources.filter(s => s !== article.source).join(', ')}
                        </span>
                      </div>
                    )}

                    <div className="flex items-center justify-between">
                      <div className="flex items-center text-sm text-gray-400">
                        <Users className="mr-1" size={14} />
                        <span>Multiple sources</span>
                      </div>
                      
                      {article.url && (
                        <a
                          href={article.url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="flex items-center text-[#79DB79] hover:text-[#6ad26a] text-sm"
                        >
                          Read more
                          <ExternalLink className="ml-1" size={14} />
                        </a>
                      )}
                    </div>
                  </div>
                </div>
              </div>
            ))}

            {newsData.articles.length === 0 && (
              <div className="text-center py-8 text-gray-400">
                No articles found. Try adjusting your search or filters.
              </div>
            )}
          </div>
        </div>
      )}

      {/* Sample Data for Testing */}
      {!newsData && (
        <div className="text-center py-8 text-gray-400">
          <TrendingUp className="mx-auto mb-4 text-gray-600" size={48} />
          <p>Search for news topics to get started</p>
          <p className="text-sm mt-2">Try searching for "AI", "technology", or "business"</p>
        </div>
      )}
    </div>
  );
};

export default NewsDisplay;
