import React, { useState, useEffect } from 'react';
import { Trash2, Edit3, Calendar, Hash, Image as ImageIcon, Clock, TrendingUp, Filter } from 'lucide-react';
import axios from 'axios';
import MarkdownRenderer from './MarkdownRenderer';

const ContentHistory = () => {
  const [contentList, setContentList] = useState([]);
  const [loading, setLoading] = useState(true);
  const [editingId, setEditingId] = useState(null);
  const [editedContent, setEditedContent] = useState('');
  const [editedHashtags, setEditedHashtags] = useState([]);
  const [filterPlatform, setFilterPlatform] = useState('all');
  const [filterDate, setFilterDate] = useState('all');

  // Helper function to clean content text from raw JSON
  const cleanContentText = (contentText) => {
    if (!contentText) return 'No content available';
    
    // Check if content is raw JSON and handle it
    if (typeof contentText === 'string' && contentText.trim().startsWith('{')) {
      try {
        const parsed = JSON.parse(contentText);
        return parsed.content_text || 'Content parsing error - please regenerate';
      } catch (e) {
        // Try regex extraction as fallback
        const match = contentText.match(/"content_text":\s*"([^"]*(?:\\"[^"]*)*)"/);
        if (match) {
          return match[1].replace(/\\"/g, '"');
        }
        return 'Content display error - please regenerate content';
      }
    }
    return contentText;
  };

  useEffect(() => {
    fetchContentHistory();
  }, []);

  const fetchContentHistory = async () => {
    try {
      const response = await axios.get('/content/');
      setContentList(response.data);
    } catch (error) {
      // Handle error silently
    } finally {
      setLoading(false);
    }
  };

  const handleDelete = async (contentId) => {
    if (!window.confirm('Are you sure you want to delete this content?')) return;

    try {
      await axios.delete(`/content/${contentId}`);
      setContentList(prev => prev.filter(content => content.id !== contentId));
    } catch (error) {
      // Handle error silently
    }
  };

  const handleEdit = (content) => {
    setEditingId(content.id);
    setEditedContent(cleanContentText(content.content_text));
    setEditedHashtags(content.hashtags || []);
  };

  const handleSaveEdit = async (contentId) => {
    try {
      const response = await axios.put(`/content/${contentId}`, {
        content_text: editedContent,
        hashtags: editedHashtags
      });

      setContentList(prev => 
        prev.map(content => 
          content.id === contentId ? response.data : content
        )
      );

      setEditingId(null);
      setEditedContent('');
      setEditedHashtags([]);
    } catch (error) {
      // Handle error silently
    }
  };

  const handleCancelEdit = () => {
    setEditingId(null);
    setEditedContent('');
    setEditedHashtags([]);
  };

  const addHashtag = (hashtag) => {
    if (!editedHashtags.includes(hashtag)) {
      setEditedHashtags(prev => [...prev, hashtag]);
    }
  };

  const removeHashtag = (hashtag) => {
    setEditedHashtags(prev => prev.filter(h => h !== hashtag));
  };

  const formatDate = (dateString) => {
    // Convert UTC to Kolkata timezone (IST: UTC+5:30)
    const utcDate = new Date(dateString);
    const istDate = new Date(utcDate.getTime() + (5.5 * 60 * 60 * 1000));
    
    return istDate.toLocaleDateString('en-IN', {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
      timeZone: 'Asia/Kolkata'
    });
  };

  const getDateRange = (filter) => {
    const now = new Date();
    const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
    
    switch (filter) {
      case 'today':
        return { start: today, end: new Date(today.getTime() + 24 * 60 * 60 * 1000) };
      case 'yesterday':
        const yesterday = new Date(today.getTime() - 24 * 60 * 60 * 1000);
        return { start: yesterday, end: today };
      case 'this_week':
        const startOfWeek = new Date(today);
        startOfWeek.setDate(today.getDate() - today.getDay());
        return { start: startOfWeek, end: new Date(startOfWeek.getTime() + 7 * 24 * 60 * 60 * 1000) };
      case 'last_week':
        const lastWeekStart = new Date(today);
        lastWeekStart.setDate(today.getDate() - today.getDay() - 7);
        const lastWeekEnd = new Date(lastWeekStart.getTime() + 7 * 24 * 60 * 60 * 1000);
        return { start: lastWeekStart, end: lastWeekEnd };
      case 'this_month':
        const startOfMonth = new Date(now.getFullYear(), now.getMonth(), 1);
        const endOfMonth = new Date(now.getFullYear(), now.getMonth() + 1, 1);
        return { start: startOfMonth, end: endOfMonth };
      case 'last_month':
        const startOfLastMonth = new Date(now.getFullYear(), now.getMonth() - 1, 1);
        const endOfLastMonth = new Date(now.getFullYear(), now.getMonth(), 1);
        return { start: startOfLastMonth, end: endOfLastMonth };
      default:
        return null;
    }
  };

  const getPlatformColor = (platform) => {
    const colors = {
      linkedin: 'from-blue-500 to-blue-600',
      twitter: 'from-sky-500 to-blue-500',
      instagram: 'from-pink-500 to-purple-500',
      facebook: 'from-blue-600 to-blue-700'
    };
    return colors[platform] || 'from-gray-500 to-gray-600';
  };

  const getPlatformIcon = (platform) => {
    const icons = {
      linkedin: (
        <svg className="w-5 h-5" viewBox="0 0 24 24" fill="currentColor">
          <path d="M20.447 20.452h-3.554v-5.569c0-1.328-.027-3.037-1.852-3.037-1.853 0-2.136 1.445-2.136 2.939v5.667H9.351V9h3.414v1.561h.046c.477-.9 1.637-1.85 3.37-1.85 3.601 0 4.267 2.37 4.267 5.455v6.286zM5.337 7.433c-1.144 0-2.063-.926-2.063-2.065 0-1.138.92-2.063 2.063-2.063 1.14 0 2.064.925 2.064 2.063 0 1.139-.925 2.065-2.064 2.065zm1.782 13.019H3.555V9h3.564v11.452zM22.225 0H1.771C.792 0 0 .774 0 1.729v20.542C0 23.227.792 24 1.771 24h20.451C23.2 24 24 23.227 24 22.271V1.729C24 .774 23.2 0 22.222 0h.003z"/>
        </svg>
      ),
      twitter: (
        <svg className="w-5 h-5" viewBox="0 0 24 24" fill="currentColor">
          <path d="M23.953 4.57a10 10 0 01-2.825.775 4.958 4.958 0 002.163-2.723c-.951.555-2.005.959-3.127 1.184a4.92 4.92 0 00-8.384 4.482C7.69 8.095 4.067 6.13 1.64 3.162a4.822 4.822 0 00-.666 2.475c0 1.71.87 3.213 2.188 4.096a4.904 4.904 0 01-2.228-.616v.06a4.923 4.923 0 003.946 4.827 4.996 4.996 0 01-2.212.085 4.936 4.936 0 004.604 3.417 9.867 9.867 0 01-6.102 2.105c-.39 0-.779-.023-1.17-.067a13.995 13.995 0 007.557 2.209c9.053 0 13.998-7.496 13.998-13.985 0-.21 0-.42-.015-.63A9.935 9.935 0 0024 4.59z"/>
        </svg>
      ),
      instagram: (
        <svg className="w-5 h-5" viewBox="0 0 24 24" fill="currentColor">
          <path d="M12 2.163c3.204 0 3.584.012 4.85.07 3.252.148 4.771 1.691 4.919 4.919.058 1.265.069 1.645.069 4.849 0 3.205-.012 3.584-.069 4.849-.149 3.225-1.664 4.771-4.919 4.919-1.266.058-1.644.07-4.85.07-3.204 0-3.584-.012-4.849-.07-3.26-.149-4.771-1.699-4.919-4.92-.058-1.265-.07-1.644-.07-4.849 0-3.204.013-3.583.07-4.849.149-3.227 1.664-4.771 4.919-4.919 1.266-.057 1.645-.069 4.849-.069zm0-2.163c-3.259 0-3.667.014-4.947.072-4.358.2-6.78 2.618-6.98 6.98-.059 1.281-.073 1.689-.073 4.948 0 3.259.014 3.668.072 4.948.2 4.358 2.618 6.78 6.98 6.98 1.281.058 1.689.072 4.948.072 3.259 0 3.668-.014 4.948-.072 4.354-.2 6.782-2.618 6.979-6.98.059-1.28.073-1.689.073-4.948 0-3.259-.014-3.667-.072-4.947-.196-4.354-2.617-6.78-6.979-6.98-1.281-.059-1.69-.073-4.949-.073zm0 5.838c-3.403 0-6.162 2.759-6.162 6.162s2.759 6.163 6.162 6.163 6.162-2.759 6.162-6.163c0-3.403-2.759-6.162-6.162-6.162zm0 10.162c-2.209 0-4-1.79-4-4 0-2.209 1.791-4 4-4s4 1.791 4 4c0 2.21-1.791 4-4 4zm6.406-11.845c-.796 0-1.441.645-1.441 1.44s.645 1.44 1.441 1.44c.795 0 1.439-.645 1.439-1.44s-.644-1.44-1.439-1.44z"/>
        </svg>
      ),
      facebook: (
        <svg className="w-5 h-5" viewBox="0 0 24 24" fill="currentColor">
          <path d="M24 12.073c0-6.627-5.373-12-12-12s-12 5.373-12 12c0 5.99 4.388 10.954 10.125 11.854v-8.385H7.078v-3.47h3.047V9.43c0-3.007 1.792-4.669 4.533-4.669 1.312 0 2.686.235 2.686.235v2.953H15.83c-1.491 0-1.956.925-1.956 1.874v2.25h3.328l-.532 3.47h-2.796v8.385C19.612 23.027 24 18.062 24 12.073z"/>
        </svg>
      )
    };
    return icons[platform] || (
      <svg className="w-5 h-5" viewBox="0 0 24 24" fill="currentColor">
        <path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm-2 15l-5-5 1.41-1.41L10 14.17l7.59-7.59L19 8l-9 9z"/>
      </svg>
    );
  };

  const getDomainColor = (domain) => {
    const colors = {
      tech: 'bg-blue-100 text-blue-700',
      business: 'bg-green-100 text-green-700',
      news: 'bg-red-100 text-red-700',
      sports: 'bg-orange-100 text-orange-700',
      entertainment: 'bg-purple-100 text-purple-700',
      health: 'bg-pink-100 text-pink-700',
      education: 'bg-indigo-100 text-indigo-700'
    };
    return colors[domain] || 'bg-gray-100 text-gray-700';
  };

  const filteredContent = contentList.filter(content => {
    // Platform filter
    if (filterPlatform !== 'all' && content.platform !== filterPlatform) return false;
    
    // Date filter
    if (filterDate !== 'all') {
      const dateRange = getDateRange(filterDate);
      if (dateRange) {
        const contentDate = new Date(content.created_at);
        if (contentDate < dateRange.start || contentDate >= dateRange.end) return false;
      }
    }
    
    return true;
  });

  if (loading) {
    return (
      <div className="flex justify-center items-center h-64">
        <div className="text-center">
          <div className="animate-spin rounded-full h-12 w-12 border-b-2 mx-auto mb-4" style={{ borderColor: '#79DB79', borderBottomColor: 'transparent' }}></div>
          <p className="text-gray-400">Loading your content...</p>
        </div>
      </div>
    );
  }

  if (contentList.length === 0) {
    return (
      <div className="text-center py-20">
        <div className="w-24 h-24 mx-auto mb-6 rounded-full flex items-center justify-center" style={{ background: 'linear-gradient(180deg, #7EDD7E 0%, #57C957 100%)' }}>
          <Hash className="w-12 h-12 text-black" />
        </div>
        <h3 className="text-xl font-semibold text-gray-100 mb-3">No content yet</h3>
        <p className="text-gray-400 max-w-md mx-auto">
          Start creating content in the AI Chat tab to see your history here. 
          Your generated posts will appear here for easy access and editing.
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-4 text-gray-200">
      {/* Header and Stats */}
      <div className="rounded-xl shadow-sm border p-4" style={{ background: '#1D2027', borderColor: '#1D2027' }}>
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center space-x-3">
            <div className="w-10 h-10 rounded-lg flex items-center justify-center" style={{ background: 'linear-gradient(180deg, #7EDD7E 0%, #57C957 100%)' }}>
              <TrendingUp className="w-5 h-5 text-black" />
            </div>
            <div>
              <h2 className="text-xl font-bold text-gray-100">Content History</h2>
              <p className="text-sm text-gray-400">Manage and track all your generated content</p>
            </div>
          </div>
          <div className="text-right">
            <div className="text-2xl font-bold text-gray-100">{contentList.length}</div>
            <div className="text-xs text-gray-400">Total Posts</div>
          </div>
        </div>

        {/* Filters */}
        <div className="flex flex-wrap gap-3">
          <div className="flex items-center space-x-2">
            <Filter className="w-4 h-4 text-gray-400" />
            <span className="text-sm font-medium text-gray-300">Filter:</span>
          </div>
          
          <select
            value={filterDate}
            onChange={(e) => setFilterDate(e.target.value)}
            className="px-3 py-1.5 rounded-md text-sm focus:outline-none bg-[#121318] border border-[#1D2027] text-gray-200 focus:ring-2"
            style={{ focusRing: '#79DB79' }}
          >
            <option value="all">All Time</option>
            <option value="today">Today</option>
            <option value="yesterday">Yesterday</option>
            <option value="this_week">This Week</option>
            <option value="last_week">Last Week</option>
            <option value="this_month">This Month</option>
            <option value="last_month">Last Month</option>
          </select>

          <select
            value={filterPlatform}
            onChange={(e) => setFilterPlatform(e.target.value)}
            className="px-3 py-1.5 rounded-md text-sm focus:outline-none bg-[#121318] border border-[#1D2027] text-gray-200 focus:ring-2"
            style={{ focusRing: '#79DB79' }}
          >
            <option value="all">All Platforms</option>
            <option value="linkedin">LinkedIn</option>
            <option value="twitter">Twitter</option>
            <option value="instagram">Instagram</option>
            <option value="facebook">Facebook</option>
          </select>
        </div>
      </div>

      {/* Content Grid */}
      <div className="grid gap-4">
        {filteredContent.map((content) => (
          <div key={content.id} className="rounded-xl shadow-sm border overflow-hidden hover:shadow-md transition-all duration-200" style={{ background: '#1D2027', borderColor: '#1D2027' }}>
            {/* Content Header */}
            <div className="p-4 border-b border-[#1D2027]">
              <div className="flex items-center justify-between mb-3">
                <div className="flex items-center space-x-3">
                  <div className={`w-8 h-8 bg-gradient-to-r ${getPlatformColor(content.platform)} rounded-lg flex items-center justify-center text-white`}>
                    {getPlatformIcon(content.platform)}
                  </div>
                  <div className="flex items-center space-x-3">
                    <span className="text-sm font-semibold text-gray-100 capitalize">
                      {content.platform}
                    </span>
                    <span className={`text-xs px-2 py-1 rounded-full`} style={{ background: '#121318', color: '#79DB79', border: '1px solid #1D2027' }}>
                      {content.domain}
                    </span>
                    <div className="flex items-center text-xs text-gray-400">
                      <Clock className="w-3 h-3 mr-1" />
                      {formatDate(content.created_at)}
                    </div>
                  </div>
                </div>
                
                <div className="flex space-x-1">
                  <button
                    onClick={() => handleEdit(content)}
                    className="p-1.5 text-gray-300 hover:text-[#79DB79] hover:bg-[#121318] rounded-md transition-colors border border-transparent hover:border-[#1D2027]"
                    title="Edit content"
                  >
                    <Edit3 className="w-4 h-4" />
                  </button>
                  <button
                    onClick={() => handleDelete(content.id)}
                    className="p-1.5 text-gray-300 hover:text-red-400 hover:bg-red-900/20 rounded-md transition-colors border border-transparent hover:border-red-900/30"
                    title="Delete content"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              </div>

              {/* Prompt */}
              <div className="rounded-md p-2 border" style={{ background: '#121318', borderColor: '#1D2027' }}>
                <div className="flex items-center space-x-2 mb-1">
                  <div className="w-3 h-3 flex items-center justify-center">
                    <img src="/simbli.png" alt="Simbli" className="w-3 h-3" />
                  </div>
                  <span className="text-xs font-medium text-gray-400">Prompt</span>
                </div>
                <p className="text-xs text-gray-300 italic">"{content.prompt}"</p>
              </div>
            </div>

            {/* Content Body */}
            <div className="p-4">
              {editingId === content.id ? (
                <div className="space-y-4">
                  <div>
                    <label className="block text-sm font-medium text-gray-300 mb-2">Content Text</label>
                    <textarea
                      value={editedContent}
                      onChange={(e) => setEditedContent(e.target.value)}
                      rows={4}
                      className="w-full px-3 py-2 rounded-lg focus:outline-none focus:ring-2 resize-none text-sm bg-[#121318] border border-[#1D2027] text-gray-200 focus:ring-[#79DB79]"
                    />
                  </div>
                  
                  <div>
                    <label className="block text-sm font-medium text-gray-300 mb-2">Hashtags</label>
                    <div className="flex flex-wrap gap-1 mb-2">
                      {editedHashtags.map((hashtag, index) => (
                        <span
                          key={index}
                          className="inline-flex items-center text-xs px-2 py-1 rounded-full border"
                          style={{ background: 'rgba(23,88,23,0.3)', color: '#79DB79', borderColor: '#175817' }}
                        >
                          {hashtag}
                          <button
                            onClick={() => removeHashtag(hashtag)}
                            className="ml-1 w-3 h-3 rounded-full flex items-center justify-center"
                            style={{ color: '#79DB79' }}
                          >
                            ×
                          </button>
                        </span>
                      ))}
                    </div>
                    <input
                      type="text"
                      placeholder="Add new hashtag and press Enter"
                      onKeyPress={(e) => {
                        if (e.key === 'Enter' && e.target.value.trim()) {
                          addHashtag(e.target.value.trim());
                          e.target.value = '';
                        }
                      }}
                      className="w-full px-3 py-2 rounded-lg focus:outline-none focus:ring-2 text-sm bg-[#121318] border border-[#1D2027] text-gray-200 focus:ring-[#79DB79]"
                    />
                  </div>

                  <div className="flex space-x-2">
                    <button
                      onClick={() => handleSaveEdit(content.id)}
                      className="px-3 py-1.5 text-sm rounded-lg transition-all duration-200 text-black border border-[#175817] hover:shadow-md"
                      style={{ background: 'linear-gradient(180deg, #7EDD7E 0%, #57C957 100%)' }}
                    >
                      Save Changes
                    </button>
                    <button
                      onClick={handleCancelEdit}
                      className="px-3 py-1.5 bg-[#121318] text-gray-300 rounded-lg hover:bg-[#1D2027] transition-colors text-sm border border-[#1D2027]"
                    >
                      Cancel
                    </button>
                  </div>
                </div>
              ) : (
                <div className="space-y-4">
                  {/* Content Text */}
                  <div className="rounded-lg p-4 border max-w-2xl" style={{ background: '#121318', borderColor: '#1D2027' }}>
                    <div className="text-gray-200 text-base leading-relaxed">
                      <MarkdownRenderer enableInline={false} content={cleanContentText(content.content_text)} />
                    </div>
                  </div>
                  
                  {/* Hashtags */}
                  {(content.hashtags || []).length > 0 && (
                    <div className="flex flex-wrap gap-1">
                      {(content.hashtags || []).map((hashtag, index) => (
                        <span
                          key={index}
                          className="inline-flex items-center px-2 py-1 text-xs rounded-full border"
                          style={{ background: 'rgba(23,88,23,0.3)', color: '#79DB79', borderColor: '#175817' }}
                        >
                          <Hash className="w-3 h-3 mr-1" />
                          {hashtag.replace('#', '')}
                        </span>
                      ))}
                    </div>
                  )}

                  {/* Image */}
                  {content.image_url && (
                    <div className="rounded-lg p-3 border max-w-lg" style={{ background: '#121318', borderColor: '#1D2027' }}>
                      <img
                        src={`http://localhost:8000${content.image_url}`}
                        alt="Content image"
                        className="w-full rounded-lg border"
                        style={{ borderColor: '#1D2027', maxHeight: '300px', objectFit: 'contain' }}
                      />
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>
        ))}
      </div>

      {filteredContent.length === 0 && contentList.length > 0 && (
        <div className="text-center py-12 rounded-2xl shadow-lg border" style={{ background: '#1D2027', borderColor: '#1D2027' }}>
          <Filter className="w-16 h-16 mx-auto mb-4 text-gray-300" />
          <h3 className="text-lg font-medium text-gray-100 mb-2">No content matches your filters</h3>
          <p className="text-gray-400">Try adjusting your date or platform filters</p>
        </div>
      )}
    </div>
  );
};

export default ContentHistory;
