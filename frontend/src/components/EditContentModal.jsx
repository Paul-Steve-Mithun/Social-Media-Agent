import React, { useState, useRef, useEffect } from 'react';
import { X, Upload, RefreshCw, Target, Calendar, Clock, Zap, CheckCircle, ExternalLink, Copy, Check } from 'lucide-react';
import axios from 'axios';
import MarkdownRenderer from './MarkdownRenderer';
import Swal from 'sweetalert2';
import { useNavigate } from 'react-router-dom';

// Use shared MarkdownRenderer

const EditContentModal = ({ 
  isOpen, 
  onClose, 
  content, 
  onContentUpdate,
  publishSuccessMap,
  setPublishSuccessMap 
}) => {
  const [editedContent, setEditedContent] = useState('');
  const [editedHashtags, setEditedHashtags] = useState([]);
  const [previewMode, setPreviewMode] = useState(false);
  const [selectedPlatform, setSelectedPlatform] = useState('linkedin');
  const [publishing, setPublishing] = useState(false);
  const [scheduling, setScheduling] = useState(false);
  const [reschedulePostId, setReschedulePostId] = useState(null);
  const [showScheduleModal, setShowScheduleModal] = useState(false);
  const [scheduleDate, setScheduleDate] = useState('');
  const [scheduleTime, setScheduleTime] = useState('');
  const [suggestedTimes, setSuggestedTimes] = useState([]);
  const [selectedSuggestedTime, setSelectedSuggestedTime] = useState(null);
  const [copiedUrl, setCopiedUrl] = useState(false);
  const [currentContent, setCurrentContent] = useState(null);
  const [regenerating, setRegenerating] = useState(false);

  // Regeneration badge helpers (read shared state written by chat)
  const getRegeneratedMap = () => {
    try {
      return JSON.parse(localStorage.getItem('simbli_regenerated_map') || '{}');
    } catch (_) { return {}; }
  };
  const isRecentlyRegenerated = (contentId, windowMs = 2 * 60 * 1000) => {
    try {
      const map = getRegeneratedMap();
      const ts = map?.[String(contentId)];
      return typeof ts === 'number' && (Date.now() - ts) < windowMs;
    } catch (_) { return false; }
  };
  
  const fileInputRef = useRef(null);
  const navigate = useNavigate();

  // Ensure auth header is always sent, even if axios defaults are not set yet in this scope
  const getAuthConfig = () => {
    try {
      const token = localStorage.getItem('access-token');
      if (token) {
        return { headers: { Authorization: `Bearer ${token}` } };
      }
    } catch (e) {}
    return {};
  };

  // Ensure selected platform is connected; if not, prompt and route to social tab
  const promptConnectIfNeeded = async (platform) => {
    try {
      const resp = await axios.get('/auth/social-connections', getAuthConfig());
      const normalize = (p) => (typeof p === 'string' ? p.toLowerCase() : (p?.value || p || '').toString().toLowerCase());
      const list = Array.isArray(resp.data) ? resp.data : [];
      const found = list.find((c) => normalize(c.platform) === platform);
      const connected = Boolean(found?.is_connected ?? found?.connected);
      if (connected) return true;
      const result = await Swal.fire({
        text: `You have not connected your ${platform === 'twitter' ? 'X (Twitter)' : platform.charAt(0).toUpperCase() + platform.slice(1)} account yet. Connect now to publish or schedule.`,
        background: '#09090B',
        color: '#E5E7EB',
        showCancelButton: true,
        confirmButtonText: 'Connect',
        cancelButtonText: 'Cancel',
        buttonsStyling: false,
        width: 460,
        customClass: {
          popup: 'swal2-popup-custom',
          confirmButton: 'swal2-confirm-custom',
          cancelButton: 'swal2-cancel-custom',
        },
      });
      if (result.isConfirmed) {
        navigate(`/dashboard?tab=social`);
      }
      return false;
    } catch (err) {
      navigate(`/dashboard?tab=social`);
      return false;
    }
  };

  const platforms = [
    { value: 'linkedin', label: 'LinkedIn', color: 'bg-blue-600', directPublish: true, charLimit: 3000 },
    { value: 'twitter', label: 'X (Twitter)', color: 'bg-gray-900', directPublish: true, charLimit: 280 },
    { value: 'instagram', label: 'Instagram', color: 'bg-pink-600', directPublish: false, charLimit: 2200 },
    { value: 'facebook', label: 'Facebook', color: 'bg-blue-700', directPublish: false, charLimit: 63206 }
  ];

  // Platform logo components
  const PlatformIcons = {
    linkedin: () => (
      <svg className="w-4 h-4" viewBox="0 0 24 24" fill="currentColor">
        <path d="M20.447 20.452h-3.554v-5.569c0-1.328-.027-3.037-1.852-3.037-1.853 0-2.136 1.445-2.136 2.939v5.667H9.351V9h3.414v1.561h.046c.477-.9 1.637-1.85 3.37-1.85 3.601 0 4.267 2.37 4.267 5.455v6.286zM5.337 7.433c-1.144 0-2.063-.926-2.063-2.065 0-1.138.92-2.063 2.063-2.063 1.14 0 2.064.925 2.064 2.063 0 1.139-.925 2.065-2.064 2.065zm1.782 13.019H3.555V9h3.564v11.452zM22.225 0H1.771C.792 0 0 .774 0 1.729v20.542C0 23.227.792 24 1.771 24h20.451C23.2 24 24 23.227 24 22.271V1.729C24 .774 23.2 0 22.222 0h.003z"/>
      </svg>
    ),
    twitter: () => (
      <svg className="w-4 h-4" viewBox="0 0 24 24" fill="currentColor">
        <path d="M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-5.214-6.817L4.99 21.75H1.68l7.73-8.835L1.254 2.25H8.08l4.713 6.231zm-1.161 17.52h1.833L7.084 4.126H5.117z"/>
      </svg>
    ),
    instagram: () => (
      <svg className="w-4 h-4" viewBox="0 0 24 24" fill="currentColor">
        <path d="M12 2.163c3.204 0 3.584.012 4.85.07 3.252.148 4.771 1.691 4.919 4.919.058 1.265.069 1.645.069 4.849 0 3.205-.012 3.584-.069 4.849-.149 3.225-1.664 4.771-4.919 4.919-1.266.058-1.644.07-4.85.07-3.204 0-3.584-.012-4.849-.07-3.26-.149-4.771-1.699-4.919-4.92-.058-1.265-.07-1.644-.07-4.849 0-3.204.013-3.583.07-4.849.149-3.227 1.664-4.771 4.919-4.919 1.266-.057 1.645-.069 4.849-.069zm0-2.163c-3.259 0-3.667.014-4.947.072-4.358.2-6.78 2.618-6.98 6.98-.059 1.281-.073 1.689-.073 4.948 0 3.259.014 3.668.072 4.948.2 4.358 2.618 6.78 6.98 6.98 1.281.058 1.689.072 4.948.072 3.259 0 3.668-.014 4.948-.072 4.354-.2 6.782-2.618 6.979-6.98.059-1.28.073-1.689.073-4.948 0-3.259-.014-3.667-.072-4.947-.196-4.354-2.617-6.78-6.979-6.98-1.281-.059-1.69-.073-4.949-.073zm0 5.838c-3.403 0-6.162 2.759-6.162 6.162s2.759 6.163 6.162 6.163 6.162-2.759 6.162-6.163c0-3.403-2.759-6.162-6.162-6.162zm0 10.162c-2.209 0-4-1.79-4-4 0-2.209 1.791-4 4-4s4 1.791 4 4c0 2.21-1.791 4-4 4zm6.406-11.845c-.796 0-1.441.645-1.441 1.44s.645 1.44 1.441 1.44c.795 0 1.439-.645 1.439-1.44s-.644-1.44-1.439-1.44z"/>
      </svg>
    ),
    facebook: () => (
      <svg className="w-4 h-4" viewBox="0 0 24 24" fill="currentColor">
        <path d="M24 12.073c0-6.627-5.373-12-12-12s-12 5.373-12 12c0 5.99 4.388 10.954 10.125 11.854v-8.385H7.078v-3.47h3.047V9.43c0-3.007 1.792-4.669 4.533-4.669 1.312 0 2.686.235 2.686.235v2.953H15.83c-1.491 0-1.956.925-1.956 1.874v2.25h3.328l-.532 3.47h-2.796v8.385C19.612 23.027 24 18.062 24 12.073z"/>
      </svg>
    )
  };

  // Initialize content when modal opens
  useEffect(() => {
    if (isOpen && content) {
      setCurrentContent(content);
      setEditedContent(formatContentForUI(content.content_text));
      setEditedHashtags(content.hashtags || []);
      // Prefill reschedule info if already scheduled in parent state (passed via props map)
      const sched = publishSuccessMap?.[content.id]?.[selectedPlatform];
      if (sched?.isScheduled && sched?.scheduledTime) {
        try {
          const date = new Date(sched.scheduledTime);
          setScheduleDate(date.toISOString().split('T')[0]);
          setScheduleTime(date.toTimeString().slice(0, 5));
        } catch (_) {}
        setReschedulePostId(sched.scheduledPostId || null);
      } else {
        setReschedulePostId(null);
      }
    }
  }, [isOpen, content]);

  // Prevent background scrolling when modal is open
  useEffect(() => {
    if (isOpen) {
      // Prevent body scroll
      document.body.style.overflow = 'hidden';
      // Focus on modal for accessibility
      const modalElement = document.querySelector('[data-modal="edit-content"]');
      if (modalElement) {
        modalElement.focus();
      }
    } else {
      // Restore body scroll
      document.body.style.overflow = 'unset';
    }

    // Cleanup function to restore scroll when component unmounts
    return () => {
      document.body.style.overflow = 'unset';
    };
  }, [isOpen]);

  // Get current platform character limit
  const getCurrentCharLimit = () => {
    const platform = platforms.find(p => p.value === selectedPlatform);
    return platform?.charLimit || 3000;
  };

  // Get current character count
  const getCurrentCharCount = () => {
    return editedContent.length;
  };

  // Check if content exceeds limit
  const isOverLimit = () => {
    return getCurrentCharCount() > getCurrentCharLimit();
  };

  // Get character count color
  const getCharCountColor = () => {
    const count = getCurrentCharCount();
    const limit = getCurrentCharLimit();
    const percentage = (count / limit) * 100;
    
    if (percentage >= 100) return 'text-red-600';
    if (percentage >= 80) return 'text-yellow-600';
    return 'text-gray-500';
  };

  // Helper functions
  // Helper functions
const formatContentForUI = (contentText) => {
  if (!contentText) return 'No content available';
  
  // Remove all markdown formatting except line breaks and lists
  let result = contentText
    .replace(/\*\*([^*]+)\*\*/g, '$1')  // Remove bold
    .replace(/\*([^*]+)\*/g, '$1');     // Remove italic

  // --- CHANGED: merge "2.\nText" into "2. Text"
  result = result.replace(/(\d+)\.\s*\n\s*([^\n]+)/g, '$1. $2'); // CHANGED

  // Keep line breaks and list formatting
  result = result.replace(/(\d+\.\s+[^,]*?),\s*(?=\d+\.)/g, '$1\n');
  result = result.replace(/(\d+\.\s+)/g, '\n$1');
  result = result.replace(/(\d+\.\s+[^.]*\.)\s*([A-Z])/g, '$1\n$2');
  result = result.replace(/(•\s+[^•]*?),\s*(?=•)/g, '$1\n');
  result = result.replace(/([a-z]):\s*(•)/g, '$1:\n$2');
  result = result.trim();
  result = result.replace(/\n{3,}/g, '\n\n');
  
  return result;
};

const formatContentForSocialMedia = (contentText) => {
  if (!contentText) return 'No content available';
  
  let processedContent = contentText
    .replace(/\*\*([^*]+)\*\*/g, '$1')
    .replace(/\*([^*]+)\*/g, '$1');

  let result = processedContent;

  // --- CHANGED: merge "2.\nText" into "2. Text"
  result = result.replace(/(\d+)\.\s*\n\s*([^\n]+)/g, '$1. $2'); // CHANGED

  result = result.replace(/(\d+\.\s+[^,]*?),\s*(?=\d+\.)/g, '$1\n\n');
  result = result.replace(/(\d+\.\s+)/g, '\n\n$1');
  result = result.replace(/(\d+\.\s+[^.]*\.)\s*([A-Z])/g, '$1\n\n$2');
  result = result.replace(/(•\s+[^•]*?),\s*(?=•)/g, '$1\n');
  result = result.replace(/([a-z]):\s*(•)/g, '$1:\n$2');
  result = result.trim();
  result = result.replace(/\n{3,}/g, '\n\n');
  
  return result;
};


  // Handler functions
  const handleSaveChanges = async () => {
    if (!currentContent) return;

    try {
      const response = await axios.put(`/content/${currentContent.id}`, {
        content_text: editedContent,
        hashtags: editedHashtags
      }, getAuthConfig());

      // Update the content in parent component
      onContentUpdate(response.data);
      onClose();
    } catch (error) {
      console.error('Error saving changes:', error);
    }
  };

  const handlePublish = async () => {
    if (!currentContent || publishing) return;

    setPublishing(true);

    try {
      const ok = await promptConnectIfNeeded(selectedPlatform);
      if (!ok) { setPublishing(false); return; }
      const formattedContent = {
        ...currentContent,
        content_text: formatContentForSocialMedia(editedContent),
        hashtags: editedHashtags
      };

      const response = await axios.post(`/content/publish/${selectedPlatform}/${currentContent.id}`, {
        formatted_content: formattedContent
      }, getAuthConfig());
      
      if (response.data.success) {
        setPublishSuccessMap(prev => ({
          ...prev,
          [currentContent.id]: {
            ...prev[currentContent.id],
            [selectedPlatform]: {
              success: true,
              message: response.data.message || 'Content published successfully!',
              postUrl: response.data.post_url,
              platform: response.data.platform,
              contentId: currentContent.id,
              testMode: response.data.test_mode || false,
              linkedinError: response.data.linkedin_error || null
            }
          }
        }));
      } else {
        if (response.data.publish_url) {
          window.open(response.data.publish_url, '_blank');
        }
      }
    } catch (error) {
      console.error('Publishing error:', error);
      
      if (error.response?.status === 400 && error.response.data.detail?.includes('not connected')) {
        // LinkedIn not connected - handle silently
      } else if (error.response?.status === 401 && error.response.data.detail?.includes('token expired')) {
        // Token expired - handle silently
      } else {
        // Fallback to manual publishing
        try {
          const fallbackResponse = await axios.get(`/content/platforms/${selectedPlatform}/publish-url`);
          const publishUrl = fallbackResponse.data.publish_url;
          window.open(publishUrl, '_blank');
        } catch (fallbackError) {
          console.error('Fallback publishing error:', fallbackError);
        }
      }
    } finally {
      setPublishing(false);
    }
  };

  const handleSchedule = async () => {
    if (!currentContent || scheduling || !scheduleDate || !scheduleTime) return;

    setScheduling(true);

    try {
      const ok = await promptConnectIfNeeded(selectedPlatform);
      if (!ok) { setScheduling(false); return; }
      const scheduledDateTime = `${scheduleDate}T${scheduleTime}:00`;
      
      const formattedContent = {
        ...currentContent,
        content_text: formatContentForSocialMedia(editedContent),
        hashtags: editedHashtags
      };
      let response;
      if (reschedulePostId) {
        response = await axios.put(`/content/scheduled/${reschedulePostId}/reschedule`, {
          scheduled_time: scheduledDateTime,
          timezone: 'Asia/Kolkata'
        }, getAuthConfig());
      } else {
        response = await axios.post(`/content/schedule/${selectedPlatform}/${currentContent.id}`, {
          content_id: currentContent.id,
          scheduled_time: scheduledDateTime,
          timezone: 'Asia/Kolkata',
          formatted_content: formattedContent
        }, getAuthConfig());
      }

      setPublishSuccessMap(prev => ({
        ...prev,
        [currentContent.id]: {
          ...prev[currentContent.id],
          [selectedPlatform]: {
            success: true,
            message: response.data.message || (reschedulePostId ? 'Content rescheduled successfully!' : 'Content scheduled successfully!'),
            postUrl: null,
            platform: selectedPlatform,
            contentId: currentContent.id,
            isScheduled: true,
            scheduledTime: scheduledDateTime,
            testMode: response.data.test_mode || false,
            schedulerError: response.data.scheduler_error || null,
            scheduledPostId: reschedulePostId || response.data.id || (prev[currentContent.id]?.[selectedPlatform]?.scheduledPostId)
          }
        }
      }));

      setShowScheduleModal(false);
      setScheduleDate('');
      setScheduleTime('');
      setReschedulePostId(null);
      
    } catch (error) {
      console.error('Scheduling error:', error);
    } finally {
      setScheduling(false);
    }
  };

  const openScheduleModal = async () => {
    const ok = await promptConnectIfNeeded(selectedPlatform);
    if (!ok) return;
    setShowScheduleModal(true);
    
    try {
      const response = await axios.get('/content/schedule/suggested-times');
      setSuggestedTimes(response.data.suggested_times);
    } catch (error) {
      console.error('Failed to load suggested times:', error);
    }
  };

  const handleUnschedule = async () => {
    try {
      const sched = publishSuccessMap?.[currentContent?.id]?.[selectedPlatform];
      const scheduledPostId = sched?.scheduledPostId;
      if (!scheduledPostId) return;
      await axios.delete(`/content/scheduled/${scheduledPostId}`, getAuthConfig());
      // Remove the platform entry to revert UI to initial state
      setPublishSuccessMap(prev => {
        const next = { ...prev };
        const perContent = { ...(next[currentContent.id] || {}) };
        delete perContent[selectedPlatform];
        if (Object.keys(perContent).length === 0) {
          delete next[currentContent.id];
        } else {
          next[currentContent.id] = perContent;
        }
        return next;
      });
      setShowScheduleModal(false);
      setReschedulePostId(null);
    } catch (error) {
      console.error('Unschedule error:', error);
    }
  };

  const handleSuggestedTimeClick = (suggestedTime) => {
    const date = new Date(suggestedTime);
    const localISODate = date.toISOString().split('T')[0];
    const localISOTime = date.toTimeString().slice(0, 5);
    
    setScheduleDate(localISODate);
    setScheduleTime(localISOTime);
    setSelectedSuggestedTime(suggestedTime);
  };

  const handleRegenerateImage = async (contentId) => {
    if (regenerating) return;
    setRegenerating(true);
    try {
      const response = await axios.post(`/content/generate-image?content_id=${contentId}`, null, getAuthConfig());
      
      // Update the content in parent component
      const updatedContent = {
        ...currentContent,
        image_url: response.data.image_url,
        isRegenerated: true
      };
      onContentUpdate(updatedContent);
      
      // Update local content state to reflect the change immediately
      setCurrentContent(updatedContent);
    } catch (error) {
      console.error('Error regenerating image:', error);
    } finally {
      setRegenerating(false);
    }
  };

  const handleImageUpload = async (file) => {
    if (!currentContent) return;

    const formData = new FormData();
    formData.append('file', file);

    try {
      const response = await axios.post(`/content/upload-image/${currentContent.id}`, formData, getAuthConfig());
      
      // Update the content in parent component
      const updatedContent = {
        ...currentContent,
        image_url: response.data.image_url
      };
      onContentUpdate(updatedContent);
      
      // Update local content state to reflect the change immediately
      setCurrentContent(updatedContent);
    } catch (error) {
      console.error('Error uploading image:', error);
    }
  };

  const handleCopyUrl = async (url) => {
    try {
      await navigator.clipboard.writeText(url);
      setCopiedUrl(true);
      setTimeout(() => setCopiedUrl(false), 2000);
    } catch (err) {
      console.error('Failed to copy URL:', err);
      const textArea = document.createElement('textarea');
      textArea.value = url;
      document.body.appendChild(textArea);
      textArea.select();
      document.execCommand('copy');
      document.body.removeChild(textArea);
      setCopiedUrl(true);
      setTimeout(() => setCopiedUrl(false), 2000);
    }
  };

  if (!isOpen || !content) return null;

  // Handle keyboard events
  const handleKeyDown = (e) => {
    if (e.key === 'Escape') {
      onClose();
    }
  };

  // Focus trap for accessibility
  const handleModalKeyDown = (e) => {
    if (e.key === 'Tab') {
      const modal = e.currentTarget;
      const focusableElements = modal.querySelectorAll(
        'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])'
      );
      const firstElement = focusableElements[0];
      const lastElement = focusableElements[focusableElements.length - 1];

      if (e.shiftKey) {
        if (document.activeElement === firstElement) {
          lastElement.focus();
          e.preventDefault();
        }
      } else {
        if (document.activeElement === lastElement) {
          firstElement.focus();
          e.preventDefault();
        }
      }
    }
  };

  return (
    <>
      {/* Markdown Content Styles */}
      <style>{`
        .markdown-content h1 {
          font-size: 1.5rem;
          font-weight: 700;
          color: #1f2937;
          margin-bottom: 1rem;
          border-bottom: 1px solid #e5e7eb;
          padding-bottom: 0.5rem;
        }
        .markdown-content h2 {
          font-size: 1.25rem;
          font-weight: 700;
          color: #1f2937;
          margin-bottom: 0.75rem;
        }
        .markdown-content h3 {
          font-size: 1.125rem;
          font-weight: 600;
          color: #1f2937;
          margin-bottom: 0.5rem;
        }
        .markdown-content strong {
          font-weight: 700 !important;
          color: #111827 !important;
          font-size: inherit;
          padding: 0.125rem 0.25rem !important;
          border-radius: 0.25rem !important;
        }
        .markdown-content em {
          font-style: italic !important;
          color: #374151 !important;
          font-size: inherit;
          padding: 0.125rem 0.25rem !important;
          border-radius: 0.25rem !important;
        }
        .markdown-content p {
          margin-bottom: 0.75rem;
          line-height: 1.6;
        }
        .markdown-content .list-item {
          display: flex;
          align-items: flex-start;
          margin-bottom: 0.5rem;
          padding: 0.25rem 0;
        }
        .markdown-content .list-item.numbered {
          gap: 0.75rem;
        }
        .markdown-content .list-item.bulleted {
          gap: 0.75rem;
        }
        .markdown-content .list-item .number {
          font-weight: 600;
          color: #059669;
          min-width: 2rem;
          flex-shrink: 0;
        }
        .markdown-content .list-item .bullet {
          color: #059669;
          font-size: 1.125rem;
          margin-top: 0.125rem;
          flex-shrink: 0;
        }
        .markdown-content .list-item .content {
          color: #374151;
          line-height: 1.6;
          flex: 1;
        }
      `}</style>
    <div 
      className="fixed inset-0 bg-black/60 backdrop-blur-md flex items-center justify-center z-50 p-4"
      data-modal="edit-content"
      tabIndex={-1}
      onKeyDown={handleModalKeyDown}
      onClick={(e) => {
        // Close modal when clicking on backdrop
        if (e.target === e.currentTarget) {
          onClose();
        }
      }}
    >
      <div 
        className="rounded-2xl shadow-2xl w-full h-full max-w-7xl max-h-[95vh] flex flex-col text-gray-200 border border-[#1D2027]"
        style={{ background: '#121318' }}
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="flex items-center justify-between p-6 border-b border-[#1D2027]">
          <div className="flex items-center space-x-3">
            <div className="w-10 h-10 rounded-xl flex items-center justify-center" style={{ background: '#1D2027' }}>
              <svg className="w-5 h-5" style={{ color: '#79DB79' }} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" />
              </svg>
            </div>
            <div>
              <h2 className="text-xl font-bold text-gray-100">Edit Content</h2>
              <p className="text-sm text-gray-400">Customize your post content and publish to social platforms</p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="w-8 h-8 bg-[#1D2027] hover:bg-[#121318] rounded-lg flex items-center justify-center text-gray-300 transition-colors border border-[#1D2027]"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Main Content */}
        <div className="flex-1 flex overflow-hidden">
          {/* Left Panel - Content Editing */}
          <div className="w-1/2 p-6 border-r border-[#1D2027] overflow-y-auto">
            {/* Content Text Editor */}
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <label className="text-sm font-semibold text-gray-300">Content Text</label>
                <div className="flex items-center space-x-2">
                  {/* Character Count */}
                  <div className={`text-xs font-medium ${getCharCountColor()}`}>
                    {getCurrentCharCount()}/{getCurrentCharLimit()}
                  </div>
                  <button
                    onClick={() => setPreviewMode(!previewMode)}
                    className="px-3 py-1 text-xs bg-[#1D2027] hover:bg-[#121318] text-gray-300 rounded-lg transition-colors border border-[#1D2027]"
                  >
                    {previewMode ? 'Edit' : 'Preview'}
                  </button>
                </div>
              </div>
              
              {previewMode ? (
                <div className="w-full p-4 border rounded-xl min-h-[200px]" style={{ background: '#1D2027', borderColor: '#1D2027' }}>
                  <MarkdownRenderer enableInline={false} content={editedContent} />
                </div>
              ) : (
                <div className="relative">
                  <textarea
                    value={editedContent}
                    onChange={(e) => {
                      const newValue = e.target.value;
                      // Allow editing beyond limit; we only warn via styles and disable publish when over limit
                      setEditedContent(newValue);
                    }}
                    rows={12}
                    className={`w-full p-4 border rounded-xl focus:outline-none focus:ring-2 resize-none text-sm leading-relaxed ${
                      isOverLimit() 
                        ? 'border-red-900/40 focus:ring-red-700 bg-red-900/10 text-red-200' 
                        : 'border-[#1D2027] focus:ring-[#79DB79] bg-[#121318] text-gray-200'
                    }`}
                    placeholder="Edit your content here... Use line breaks and lists (1. numbered lists, • bullet points)"
                  />
                  
                  {/* Character limit warning for Twitter */}
                  {selectedPlatform === 'twitter' && isOverLimit() && (
                    <div className="absolute top-2 right-2 bg-red-900/20 border border-red-900/30 rounded-lg px-2 py-1 text-red-300">
                      <div className="flex items-center space-x-1">
                        <svg className="w-3 h-3" style={{ color: '#F87171' }} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-2.5L13.732 4c-.77-.833-1.964-.833-2.732 0L3.732 16.5c-.77.833.192 2.5 1.732 2.5z" />
                        </svg>
                        <span className="text-xs font-medium">Over limit!</span>
                      </div>
                    </div>
                  )}
                </div>
              )}
              
              <div className="text-xs text-gray-400">
                <strong>Formatting Tips:</strong> Use line breaks and lists (1. numbered lists, • bullet points). Bold/italic formatting will be removed for social media.
                {selectedPlatform === 'twitter' && (
                  <span className="block mt-1 text-yellow-400 font-medium">
                    ⚠️ Twitter has a strict 280 character limit. Content will be truncated if it exceeds this limit.
                  </span>
                )}
              </div>
            </div>

            {/* Hashtags Editor */}
            <div className="mt-6 space-y-3">
              <label className="text-sm font-semibold text-gray-300">Hashtags</label>
              <div className="flex flex-wrap gap-2 mb-3">
                {editedHashtags.map((hashtag, index) => (
                  <span
                    key={index}
                    className="inline-flex items-center text-sm px-3 py-1 rounded-full border"
                    style={{ background: 'rgba(23,88,23,0.3)', color: '#79DB79', borderColor: '#175817' }}
                  >
                    {hashtag}
                    <button
                      onClick={() => setEditedHashtags(prev => prev.filter(h => h !== hashtag))}
                      className="ml-2 w-4 h-4 rounded-full flex items-center justify-center"
                      style={{ color: '#79DB79' }}
                    >
                      ×
                    </button>
                  </span>
                ))}
              </div>
              <div className="relative">
                <span className="absolute left-4 top-1/2 transform -translate-y-1/2 text-gray-400 text-lg">#</span>
                <input
                  type="text"
                  placeholder="Add new hashtag and press Enter"
                  onKeyPress={(e) => {
                    if (e.key === 'Enter' && e.target.value.trim()) {
                      const hashtag = e.target.value.trim();
                      if (hashtag && !editedHashtags.includes(`#${hashtag}`)) {
                        setEditedHashtags(prev => [...prev, `#${hashtag}`]);
                        e.target.value = '';
                      }
                    }
                  }}
                  className="w-full pl-8 pr-4 py-3 rounded-xl focus:outline-none transition-all duration-200 text-sm"
                  style={{ background: '#121318', border: '1px solid #1D2027', color: '#E5E7EB', outline: 'none' }}
                />
              </div>
            </div>
          </div>

          {/* Right Panel - Image and Actions */}
          <div className="w-1/2 p-6 overflow-y-auto">
            {/* Image Display */}
            {currentContent?.image_url && (
              <div className="mb-6">
                <div className="flex items-center justify-between mb-3">
                  <h3 className="text-sm font-semibold text-gray-300">Generated Image</h3>
                  <div className="flex items-center space-x-2">
                    {/* Regenerate Image Button */}
                    <button
                      onClick={() => handleRegenerateImage(currentContent.id)}
                      disabled={regenerating}
                      className={`w-8 h-8 rounded-full flex items-center justify-center transition-colors shadow-sm border ${regenerating ? 'bg-[#121318] text-gray-500 border-[#1D2027] cursor-not-allowed' : ''}`}
                      style={!regenerating ? { background: '#1D2027', color: '#79DB79', borderColor: '#1D2027' } : undefined}
                      title="Regenerate AI Image"
                    >
                      {regenerating ? (
                        <div className="animate-spin rounded-full w-4 h-4 border-2 border-current border-t-transparent"></div>
                      ) : (
                        <RefreshCw className="w-4 h-4" />
                      )}
                    </button>
                    
                    {/* Upload Custom Image Button */}
                    <button
                      onClick={() => fileInputRef.current?.click()}
                      className="w-8 h-8 rounded-full flex items-center justify-center transition-colors shadow-sm border"
                      style={{ background: '#1D2027', color: '#79DB79', borderColor: '#1D2027' }}
                      title="Upload Custom Image"
                    >
                      <Upload className="w-4 h-4" />
                    </button>
                  </div>
                </div>
                <div className="relative">
                  {regenerating && (
                    <div className="absolute inset-0 z-10 flex items-center justify-center bg-black/40 rounded-xl">
                      <div className="animate-spin rounded-full h-8 w-8 border-2 border-[#79DB79] border-t-transparent"></div>
                    </div>
                  )}
                  <img
                    src={currentContent.image_url.startsWith('http') ? currentContent.image_url : `http://localhost:8000${currentContent.image_url}`}
                    alt="Generated content"
                    className={`w-full rounded-xl border shadow-sm ${regenerating ? 'opacity-50' : ''}`}
                    style={{ borderColor: '#1D2027', height: 'auto' }}
                  />
                  {(currentContent?.isRegenerated || isRecentlyRegenerated(currentContent?.id)) && (
                    <span className="absolute top-2 right-2 z-20 px-2 py-1 text-xs font-semibold rounded-full border" style={{ background: 'rgba(23,88,23,0.3)', color: '#79DB79', borderColor: '#175817' }}>
                      Regenerated
                    </span>
                  )}
                </div>
              </div>
            )}

            {/* Platform Selection */}
            <div className="mb-6">
              <div className="flex items-center space-x-2 mb-3">
                <Target className="w-4 h-4" style={{ color: '#79DB79' }} />
                <span className="text-sm font-semibold text-gray-300">Select Platform</span>
              </div>
              <div className="grid grid-cols-2 gap-2">
                {platforms.map((platform) => {
                  const IconComponent = PlatformIcons[platform.value];
                  const isSelected = selectedPlatform === platform.value;
                  return (
                    <button
                      key={platform.value}
                      onClick={() => setSelectedPlatform(platform.value)}
                      className={`flex flex-col items-start space-y-1 p-3 rounded-lg text-sm font-medium transition-all duration-200 border ${
                        isSelected
                          ? `${platform.color} text-white shadow-sm ring-2 ring-[#79DB79] border-[#175817]`
                          : 'bg-[#1D2027] text-gray-300 hover:bg-[#121318] border-[#1D2027]'
                      }`}
                    >
                      <div className="flex items-center space-x-2">
                        <IconComponent />
                        <span>{platform.label}</span>
                        {platform.directPublish && (
                          <span className="text-xs">⚡</span>
                        )}
                      </div>
                      <div className={`text-xs ${isSelected ? 'text-white/80' : 'text-gray-400'}`}>
                        {platform.charLimit.toLocaleString()} chars
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Success Message - show above buttons */}
            {publishSuccessMap[currentContent?.id] && publishSuccessMap[currentContent.id][selectedPlatform] && (
              <div className="mt-6 p-4 rounded-xl shadow-lg border" style={{ background: '#1D2027', borderColor: '#1D2027' }}>
                <div className="text-center">
                  <div className="w-12 h-12 mx-auto mb-3 rounded-full flex items-center justify-center shadow-md" style={{ background: 'linear-gradient(180deg, #7EDD7E 0%, #57C957 100%)' }}>
                    {publishSuccessMap[currentContent.id][selectedPlatform].isScheduled ? (
                      <Calendar className="w-6 h-6 text-black" />
                    ) : (
                      <CheckCircle className="w-6 h-6 text-black" />
                    )}
                  </div>
                  
                  <h3 className="text-lg font-bold text-gray-100 mb-2">
                    {publishSuccessMap[currentContent.id][selectedPlatform].isScheduled ? 'Successfully Scheduled' : 'Successfully Published'}
                  </h3>
                  
                  <p className="text-gray-300 text-sm mb-3">
                    {publishSuccessMap[currentContent.id][selectedPlatform].isScheduled 
                      ? 'Post scheduled and will be automatically published' 
                      : `Your content is now live on ${selectedPlatform === 'linkedin' ? 'LinkedIn' : selectedPlatform === 'twitter' ? 'X (Twitter)' : selectedPlatform.charAt(0).toUpperCase() + selectedPlatform.slice(1)}`
                    }
                  </p>
                  
                  {publishSuccessMap[currentContent.id][selectedPlatform].postUrl && (
                    <>
                      <div className="w-full h-px bg-gradient-to-r from-transparent via-[#79DB79]/40 to-transparent my-3"></div>
                      <div className="flex items-center justify-center space-x-2">
                        <button
                          onClick={() => window.open(publishSuccessMap[currentContent.id][selectedPlatform].postUrl, '_blank')}
                          className="flex items-center space-x-2 px-4 py-2 text-black rounded-lg transition-colors text-sm border border-[#175817] hover:shadow-md"
                          style={{ background: 'linear-gradient(180deg, #7EDD7E 0%, #57C957 100%)' }}
                        >
                          <ExternalLink className="w-3 h-3" />
                          <span>View Post</span>
                        </button>
                        
                        <button
                          onClick={() => handleCopyUrl(publishSuccessMap[currentContent.id][selectedPlatform].postUrl)}
                          className="flex items-center space-x-2 px-4 py-2 bg-[#1D2027] text-gray-300 border border-[#1D2027] hover:bg-[#121318] rounded-lg transition-colors text-sm"
                        >
                          {copiedUrl ? (
                            <>
                              <Check className="w-3 h-3" />
                              <span>Copied!</span>
                            </>
                          ) : (
                            <>
                              <Copy className="w-3 h-3" />
                              <span>Copy Link</span>
                            </>
                          )}
                        </button>
                      </div>
                    </>
                  )}

                  {/* Actions for scheduled posts: change time / unschedule */}
                  {publishSuccessMap[currentContent.id][selectedPlatform].isScheduled && (
                    <div className="mt-3 flex justify-center gap-2">
                      <button
                        onClick={() => openScheduleModal()}
                        className="px-3 py-1.5 rounded-lg text-xs font-medium bg-[#1D2027] text-gray-300 border border-[#1D2027] hover:bg-[#121318]"
                      >
                        Change Time
                      </button>
                      <button
                        onClick={handleUnschedule}
                        className="px-3 py-1.5 rounded-lg text-xs font-medium bg-red-900/20 text-red-300 border border-red-900/30 hover:bg-red-900/30"
                      >
                        Unschedule
                      </button>
                    </div>
                  )}
                </div>
              </div>
            )}

            {/* Action Buttons - moved below success card */}
            <div className="space-y-3">
              {/* Publish Now Button */}
              <button
                onClick={() => handlePublish()}
                disabled={publishing || isOverLimit()}
                className={`w-full flex items-center justify-center space-x-2 py-3 px-4 rounded-lg font-medium transition-all duration-200 ${
                  publishing || isOverLimit()
                    ? 'bg-[#1D2027] text-gray-500 cursor-not-allowed border border-[#1D2027]'
                    : 'text-black border border-[#175817] hover:shadow-md'
                }`}
                style={publishing || isOverLimit() ? undefined : { background: 'linear-gradient(180deg, #7EDD7E 0%, #57C957 100%)' }}
              >
                {publishing ? (
                  <>
                    <div className="animate-spin rounded-full w-4 h-4 border-2 border-current border-t-transparent"></div>
                    <span>Publishing...</span>
                  </>
                ) : isOverLimit() ? (
                  <>
                    <svg className="w-4 h-4 text-red-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-2.5L13.732 4c-.77-.833-1.964-.833-2.732 0L3.732 16.5c-.77.833.192 2.5 1.732 2.5z" />
                    </svg>
                    <span>Over Character Limit</span>
                  </>
                ) : (
                  <>
                    <Zap className="w-4 h-4" />
                    <span>Publish Now</span>
                  </>
                )}
              </button>

              {/* Schedule Button */}
              {(selectedPlatform === 'linkedin' || selectedPlatform === 'twitter') && (
                <button
                  onClick={() => openScheduleModal()}
                  disabled={publishing || isOverLimit()}
                  className={`w-full flex items-center justify-center space-x-2 py-3 px-4 rounded-lg font-medium transition-all duration-200 ${
                    publishing || isOverLimit()
                      ? 'bg-[#1D2027] text-gray-500 cursor-not-allowed border border-[#1D2027]'
                      : 'bg-[#1D2027] text-gray-300 border border-[#1D2027] hover:bg-[#121318]'
                  }`}
                >
                  <Calendar className="w-4 h-4" />
                  <span>Schedule Post</span>
                </button>
              )}
            </div>
          </div>
        </div>

        {/* Footer */}
        <div className="flex items-center justify-end space-x-3 p-6 border-t border-[#1D2027]">
          <button
            onClick={() => handleSaveChanges()}
            className="px-6 py-2 text-black rounded-lg transition-colors font-medium border border-[#175817] hover:shadow-md"
            style={{ background: 'linear-gradient(180deg, #7EDD7E 0%, #57C957 100%)' }}
          >
            Save Changes
          </button>
          <button
            onClick={onClose}
            className="px-4 py-2 text-gray-300 bg-[#1D2027] hover:bg-[#121318] rounded-lg transition-colors font-medium border border-[#1D2027]"
          >
            Cancel
          </button>
        </div>
      </div>

      {/* Hidden File Input */}
      <input
        type="file"
        ref={fileInputRef}
        onChange={(e) => {
          if (e.target.files[0]) {
            handleImageUpload(e.target.files[0]);
          }
        }}
        accept="image/*"
        className="hidden"
      />

      {/* Schedule Modal */}
      {showScheduleModal && (
        <div className="fixed inset-0 bg-black/60 backdrop-blur-md flex items-center justify-center z-60 p-4">
          <div className="rounded-2xl shadow-2xl border w-full max-w-3xl max-h-[90vh] overflow-y-auto" style={{ background: '#121318', borderColor: '#1D2027' }}>
            {/* Header */}
            <div className="relative p-5 text-white" style={{ background: 'linear-gradient(180deg, #7EDD7E 0%, #57C957 100%)' }}>
              <div className="absolute inset-0" style={{ background: 'rgba(0,0,0,0.05)' }}></div>
              <div className="relative flex items-center justify-between">
                <div className="flex items-center space-x-3">
                  <div className="w-10 h-10 rounded-xl flex items-center justify-center border" style={{ background: 'rgba(0,0,0,0.1)', borderColor: 'rgba(255,255,255,0.3)' }}>
                    <Calendar className="w-5 h-5 text-white" />
                  </div>
                  <div>
                    <h3 className="text-xl font-bold">Schedule Your Post</h3>
                    <p className="text-black/70 text-xs">Choose the perfect time to reach your audience</p>
                  </div>
                </div>
                <button
                  onClick={() => {
                    setShowScheduleModal(false);
                    setScheduleDate('');
                    setScheduleTime('');
                  }}
                  className="w-8 h-8 rounded-lg flex items-center justify-center text-white transition-all duration-200 border"
                  style={{ background: 'rgba(0,0,0,0.1)', borderColor: 'rgba(255,255,255,0.3)' }}
                >
                  <X className="w-4 h-4" />
                </button>
              </div>
            </div>

            {/* Modal Body */}
            <div className="p-5 space-y-5" style={{ background: '#121318' }}>
              {/* Suggested Times */}
              {suggestedTimes.length > 0 && (
                <div className="rounded-xl p-4 shadow-lg border" style={{ background: '#1D2027', borderColor: '#1D2027' }}>
                  <div className="flex items-center space-x-2 mb-3">
                    <div className="w-6 h-6 rounded-lg flex items-center justify-center" style={{ background: 'linear-gradient(180deg, #7EDD7E 0%, #57C957 100%)' }}>
                      <Clock className="w-3 h-3 text-black" />
                    </div>
                    <h4 className="text-sm font-semibold text-gray-100">AI Suggested Best Times</h4>
                    <div className="px-2 py-0.5 text-xs font-medium rounded-full" style={{ background: 'rgba(23,88,23,0.3)', color: '#79DB79' }}>Optimized</div>
                  </div>
                  <div className="grid grid-cols-2 md:grid-cols-4 gap-2">
                    {suggestedTimes.slice(0, 4).map((time, index) => {
                      const date = new Date(time);
                      const isToday = date.toDateString() === new Date().toDateString();
                      const isTomorrow = date.toDateString() === new Date(Date.now() + 24 * 60 * 60 * 1000).toDateString();
                      
                      let dayLabel = date.toLocaleDateString('en-US', { weekday: 'short' });
                      if (isToday) dayLabel = 'Today';
                      else if (isTomorrow) dayLabel = 'Tomorrow';

                      return (
                        <button
                          key={index}
                          onClick={() => handleSuggestedTimeClick(time)}
                          className={`group p-3 rounded-lg transition-all duration-200 text-left border ${selectedSuggestedTime === time ? 'ring-2 ring-[#79DB79] border-[#175817] bg-[#121318]' : ''}`}
                          style={{ background: '#121318', borderColor: selectedSuggestedTime === time ? '#175817' : '#1D2027' }}
                        >
                          <div className="flex items-center justify-between mb-1">
                            <div className="text-xs font-semibold text-gray-100">{dayLabel}</div>
                            {index < 2 && (
                              <div className="w-1.5 h-1.5 rounded-full animate-pulse" style={{ background: '#79DB79' }}></div>
                            )}
                          </div>
                          <div className="text-xs text-gray-400 mb-1">
                            {date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' })}
                          </div>
                          <div className="text-xs font-semibold" style={{ color: '#79DB79' }}>
                            {date.toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit', hour12: true })}
                          </div>
                        </button>
                      );
                    })}
                  </div>
                </div>
              )}

              {/* Custom Date/Time - two-column layout to reduce height */}
              <div className="rounded-xl p-4 shadow-lg border" style={{ background: '#1D2027', borderColor: '#1D2027' }}>
                <div className="flex items-center space-x-2 mb-3">
                  <div className="w-6 h-6 rounded-lg flex items-center justify-center" style={{ background: 'linear-gradient(180deg, #7EDD7E 0%, #57C957 100%)' }}>
                    <svg className="w-3 h-3 text-black" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 6V4m0 2a2 2 0 100 4m0-4a2 2 0 110 4m-6 8a2 2 0 100-4m0 4a2 2 0 100 4m0-4v2m0-6V4m6 6v10m6-2a2 2 0 100-4m0 4a2 2 0 100 4m0-4v2m0-6V4" />
                    </svg>
                  </div>
                  <h4 className="text-sm font-semibold text-gray-100">Custom Schedule</h4>
                </div>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3 items-start">
                  <div className="space-y-1">
                    <label className="block text-xs font-medium text-gray-300">Date</label>
                    <div className="relative">
                      <input
                        id="modalScheduleDateInput"
                        type="date"
                        value={scheduleDate}
                        onChange={(e) => setScheduleDate(e.target.value)}
                        min={new Date().toISOString().split('T')[0]}
                        className="w-full pr-9 px-3 py-2 rounded-lg focus:outline-none transition-all duration-200 text-sm"
                        style={{ background: '#121318', border: '1px solid #1D2027', color: '#E5E7EB' }}
                      />
                      <button
                        type="button"
                        onClick={() => {
                          const el = document.getElementById('modalScheduleDateInput');
                          if (el && typeof el.showPicker === 'function') { el.showPicker(); } else { el?.focus(); }
                        }}
                        className="absolute inset-y-0 right-2 flex items-center"
                        aria-label="Open date picker"
                      >
                        <Calendar className="w-4 h-4" style={{ color: '#79DB79' }} />
                      </button>
                    </div>
                  </div>
                  <div className="space-y-1">
                    <label className="block text-xs font-medium text-gray-300">Time</label>
                    <div className="relative">
                      <input
                        id="modalScheduleTimeInput"
                        type="time"
                        value={scheduleTime}
                        onChange={(e) => setScheduleTime(e.target.value)}
                        className="w-full pr-9 px-3 py-2 rounded-lg focus:outline-none transition-all duration-200 text-sm"
                        style={{ background: '#121318', border: '1px solid #1D2027', color: '#E5E7EB' }}
                      />
                      <button
                        type="button"
                        onClick={() => {
                          const el = document.getElementById('modalScheduleTimeInput');
                          if (el && typeof el.showPicker === 'function') { el.showPicker(); } else { el?.focus(); }
                        }}
                        className="absolute inset-y-0 right-2 flex items-center"
                        aria-label="Open time picker"
                      >
                        <Clock className="w-4 h-4" style={{ color: '#79DB79' }} />
                      </button>
                    </div>
                  </div>
                </div>
                {scheduleDate && scheduleTime && (
                  <div className="md:col-span-2 p-3 rounded-lg border" style={{ background: '#121318', borderColor: '#1D2027' }}>
                    <div className="flex items-center space-x-2">
                      <div className="w-5 h-5 rounded-full flex items-center justify-center" style={{ background: '#79DB79' }}>
                        <Clock className="w-3 h-3 text-black" />
                      </div>
                      <div>
                        <p className="text-xs font-medium text-gray-100">Scheduled for</p>
                        <p className="text-xs text-gray-300 font-semibold">
                          {new Date(`${scheduleDate}T${scheduleTime}`).toLocaleString('en-IN', {
                            timeZone: 'Asia/Kolkata',
                            dateStyle: 'full',
                            timeStyle: 'short'
                          })} IST
                        </p>
                      </div>
                    </div>
                  </div>
                )}
              </div>
            </div>

            {/* Footer */}
            <div className="backdrop-blur-sm border-t p-4" style={{ background: '#121318', borderColor: '#1D2027' }}>
              <div className="flex items-center justify-between">
                <button
                  onClick={() => {
                    setShowScheduleModal(false);
                    setScheduleDate('');
                    setScheduleTime('');
                  }}
                  className="px-4 py-2 bg-[#1D2027] hover:bg-[#121318] rounded-lg transition-all duration-200 font-medium text-sm text-gray-300 border border-[#1D2027]"
                >
                  Cancel
                </button>
                <button
                  onClick={handleSchedule}
                  disabled={scheduling || !scheduleDate || !scheduleTime || isOverLimit()}
                  className={`px-5 py-2 rounded-lg font-medium transition-all duration-200 flex items-center space-x-2 text-sm ${
                    scheduling || !scheduleDate || !scheduleTime || isOverLimit()
                      ? 'bg-[#1D2027] cursor-not-allowed text-gray-500 border border-[#1D2027]'
                      : 'text-black shadow-md hover:shadow-lg border border-[#175817]'
                  }`}
                  style={scheduling || !scheduleDate || !scheduleTime || isOverLimit() ? undefined : { background: 'linear-gradient(180deg, #7EDD7E 0%, #57C957 100%)' }}
                >
                  {scheduling ? (
                    <>
                      <div className="animate-spin rounded-full w-3 h-3 border-2 border-current border-t-transparent"></div>
                      <span>Scheduling...</span>
                    </>
                  ) : (
                    <>
                      <Calendar className="w-4 h-4" />
                      <span>Schedule Post</span>
                    </>
                  )}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
    </>
  );
};

export default EditContentModal;
