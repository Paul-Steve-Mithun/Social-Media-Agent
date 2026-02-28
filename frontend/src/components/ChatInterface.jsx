import React, { useState, useRef, useEffect, useContext } from 'react';
import { Send, Upload, Edit3, Share2, RefreshCw, Target, Copy, Check, ExternalLink, Calendar, Clock, X, CheckCircle, Zap, ClipboardCopy, ClipboardCheck, ImagePlus, Image } from 'lucide-react';
import axios from 'axios';
import { useAuth } from '../contexts/AuthContext';
import EditContentModal from './EditContentModal';
import MarkdownRenderer from './MarkdownRenderer';
import Swal from 'sweetalert2';
import { useNavigate } from 'react-router-dom';

// Rotating Messages Component
const RotatingMessages = () => {
  const [currentIndex, setCurrentIndex] = useState(0);
  
  const messages = [
    "Crafting your content...",
    "Analyzing your request...",
    "Generating creative ideas...",
    "Optimizing for engagement...",
    "Adding the perfect touch...",
    "Almost ready...",
    "Polishing the details...",
    "Finalizing your post..."
  ];

  useEffect(() => {
    const interval = setInterval(() => {
      setCurrentIndex((prevIndex) => (prevIndex + 1) % messages.length);
    }, 1500); // Change message every 1.5 seconds

    return () => clearInterval(interval);
  }, [messages.length]);

  return (
    <div className="transition-all duration-500 ease-in-out whitespace-nowrap">
      {messages[currentIndex]}
    </div>
  );
};

// Use shared MarkdownRenderer from components folder

const ChatInterface = () => {
  const { user, isAuthenticated } = useAuth();
  
  const [messages, setMessages] = useState(() => {
    // Load chat history from localStorage on component mount
    try {
      const savedMessages = localStorage.getItem('simbli_chat_messages');
      return savedMessages ? JSON.parse(savedMessages) : [];
    } catch (error) {
      console.error('Error loading chat history:', error);
      return [];
    }
  });
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [selectedPlatform, setSelectedPlatform] = useState('linkedin');

  const [currentContent, setCurrentContent] = useState(null);
  const [editingContent, setEditingContent] = useState(false);
  const [previewMode, setPreviewMode] = useState(false);

  const [editedContent, setEditedContent] = useState('');
  const [editedHashtags, setEditedHashtags] = useState([]);
  const [publishSuccessMap, setPublishSuccessMap] = useState(() => {
    // Load publish success states from localStorage on component mount
    // Structure: { contentId: { platform: { success: true, message: "...", postUrl: "..." } } }
    try {
      const savedSuccessMap = localStorage.getItem('simbli_publish_success_map');
      return savedSuccessMap ? JSON.parse(savedSuccessMap) : {};
    } catch (error) {
      console.error('Error loading publish success states:', error);
      return {};
    }
  }); // For storing platform-specific success message data for multiple contents
  const [copiedUrl, setCopiedUrl] = useState(false); // For tracking URL copy state
  const [copiedMessageId, setCopiedMessageId] = useState(null); // For copy-to-clipboard on AI messages
  const [publishing, setPublishing] = useState(false); // For tracking publishing state
  const [showScheduleModal, setShowScheduleModal] = useState(false); // For schedule modal
  const [scheduleDate, setScheduleDate] = useState(''); // For schedule date
  const [scheduleTime, setScheduleTime] = useState(''); // For schedule time
  const [scheduling, setScheduling] = useState(false); // For tracking scheduling state
  const [suggestedTimes, setSuggestedTimes] = useState([]); // For suggested posting times
  const [selectedSuggestedTime, setSelectedSuggestedTime] = useState(null); // Highlight selected suggested time
  const [currentSessionId, setCurrentSessionId] = useState(null); // Current chat session ID
  const [reschedulePostId, setReschedulePostId] = useState(null); // Scheduled post ID when rescheduling
  const [regeneratingContentId, setRegeneratingContentId] = useState(null); // Track image regeneration loading
  const [linkedinProfile, setLinkedinProfile] = useState(null); // Cached LinkedIn profile for previews
  
  // New state for image analysis - integrated with chat
  const [uploadedImage, setUploadedImage] = useState(null);
  const [imagePreview, setImagePreview] = useState(null);
  const [analyzingImage, setAnalyzingImage] = useState(false);
  
  // State for edit modal
  const [showEditModal, setShowEditModal] = useState(false);
  const [modalEditingContent, setModalEditingContent] = useState(null);
  
  const messagesEndRef = useRef(null);
  const fileInputRef = useRef(null);
  const imageAnalysisFileInputRef = useRef(null);
  const navigate = useNavigate();

  // Lightweight IndexedDB image cache so user-uploaded previews persist across refresh
  const CHAT_IMAGE_TTL_MS = 7 * 24 * 60 * 60 * 1000; // keep for ~7 days
  const imageCache = {
    open: () => new Promise((resolve, reject) => {
      try {
        const request = window.indexedDB.open('simbli_chat_images', 1);
        request.onupgradeneeded = () => {
          const db = request.result;
          if (!db.objectStoreNames.contains('images')) {
            const store = db.createObjectStore('images', { keyPath: 'key' });
            store.createIndex('timestamp', 'timestamp', { unique: false });
          }
        };
        request.onsuccess = () => resolve(request.result);
        request.onerror = () => reject(request.error);
      } catch (err) {
        resolve(null);
      }
    }),
    put: async (key, blob) => {
      try {
        const db = await imageCache.open();
        if (!db) return false;
        return await new Promise((resolve, reject) => {
          const tx = db.transaction('images', 'readwrite');
          tx.objectStore('images').put({ key, blob, timestamp: Date.now() });
          tx.oncomplete = () => resolve(true);
          tx.onerror = () => reject(tx.error);
        });
      } catch (_) { return false; }
    },
    get: async (key) => {
      try {
        const db = await imageCache.open();
        if (!db) return null;
        return await new Promise((resolve, reject) => {
          const tx = db.transaction('images', 'readonly');
          const req = tx.objectStore('images').get(key);
          req.onsuccess = () => resolve(req.result?.blob || null);
          req.onerror = () => reject(req.error);
        });
      } catch (_) { return null; }
    },
    cleanup: async (maxAgeMs) => {
      try {
        const db = await imageCache.open();
        if (!db) return false;
        return await new Promise((resolve) => {
          const tx = db.transaction('images', 'readwrite');
          const store = tx.objectStore('images');
          const allReq = store.getAll();
          allReq.onsuccess = () => {
            const now = Date.now();
            (allReq.result || []).forEach((rec) => {
              if (!rec?.timestamp || (now - rec.timestamp) > maxAgeMs) {
                try { store.delete(rec.key); } catch (_) {}
              }
            });
            resolve(true);
          };
          allReq.onerror = () => resolve(false);
        });
      } catch (_) { return false; }
    }
  };
  const generateImageKey = () => (window.crypto?.randomUUID ? window.crypto.randomUUID() : `img_${Date.now()}_${Math.random().toString(36).slice(2)}`);

  // Regeneration badge helpers (persist across components for a short window)
  const getRegeneratedMap = () => {
    try {
      return JSON.parse(localStorage.getItem('simbli_regenerated_map') || '{}');
    } catch (_) { return {}; }
  };
  const setRegeneratedMark = (contentId) => {
    try {
      const map = getRegeneratedMap();
      map[String(contentId)] = Date.now();
      localStorage.setItem('simbli_regenerated_map', JSON.stringify(map));
    } catch (_) {}
  };
  const isRecentlyRegenerated = (contentId, windowMs = 2 * 60 * 1000) => {
    try {
      const map = getRegeneratedMap();
      const ts = map?.[String(contentId)];
      return typeof ts === 'number' && (Date.now() - ts) < windowMs;
    } catch (_) { return false; }
  };

  const ensurePlatformConnected = async (platform) => {
    try {
      const token = localStorage.getItem('access-token');
      const headers = token ? { Authorization: `Bearer ${token}` } : {};
      const resp = await axios.get('/auth/social-connections', { headers });
      const normalize = (p) => (typeof p === 'string' ? p.toLowerCase() : (p?.value || p || '').toString().toLowerCase());
      const list = Array.isArray(resp.data) ? resp.data : [];
      const found = list.find((c) => normalize(c.platform) === platform);
      const connected = Boolean(found?.is_connected ?? found?.connected);
      if (connected) return true;

      await Swal.fire({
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
      // If confirmed, redirect to Social tab
      const result = await Swal.getPopup(); // getPopup does not return result; adjust: we need the result from first fire
      // Instead capture result directly
      return false;
    } catch (e) {
      // On error, still route user to connections flow
      return false;
    }
  };

  const promptConnectIfNeeded = async (platform) => {
    try {
      const token = localStorage.getItem('access-token');
      const headers = token ? { Authorization: `Bearer ${token}` } : {};
      const resp = await axios.get('/auth/social-connections', { headers });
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

  // Helper function to clean content text from raw JSON
  const cleanContentText = (contentText) => {
    if (!contentText) return 'No content available';
    
    // Check if content is raw JSON and handle it
    if (typeof contentText === 'string' && contentText.trim().startsWith('{')) {
      try {
        // First try a direct parse
        const parsed = JSON.parse(contentText);
        const text = parsed.content_text || '';
        // Unescape any stray backslash-escaped quotes or slashes
        return text.replace(/\\n/g, '\n').replace(/\\"/g, '"').replace(/\\'/g, "'").replace(/\\\\/g, '\\');
      } catch (e) {
        // Try regex extraction as fallback
        const match = contentText.match(/"content_text":\s*"([\s\S]*?)"\s*(,|\})/);
        if (match) {
          const raw = match[1];
          return raw
            .replace(/\\n/g, '\n')
            .replace(/\\r/g, '')
            .replace(/\\"/g, '"')
            .replace(/\\'/g, "'")
            .replace(/\\\\/g, '\\');
        }
        return 'Content display error - please regenerate content';
      }
    }
    return contentText;
  };

  // Strict sanitizer: remove markdown symbols, escape sequences and slashes, keep lists/numbering
  const sanitizePlainText = (text) => {
    if (!text) return '';
    let out = String(text);
    // Decode common escaped sequences first
    out = out.replace(/\\n/g, '\n').replace(/\\r/g, '').replace(/\\t/g, ' ');
    // Preserve http(s):// temporarily
    out = out.replace(/https?:\/\//g, (m) => m.replace('://', '__PROTOCOL__'));
    // Remove remaining backslashes and double forward slashes
    out = out.replace(/\\+/g, '');
    out = out.replace(/\/\/+?/g, ' ');
    // Restore protocols
    out = out.replace(/__PROTOCOL__/g, '://');
    // Strip markdown headings at start of line
    out = out.replace(/^\s*#{1,6}\s*/gm, '');
    // Strip bold/italic/backticks/underscore emphasis markers
    out = out.replace(/\*\*([^*]+)\*\*/g, '$1');
    out = out.replace(/(?<!\*)\*([^*]+)\*(?!\*)/g, '$1');
    out = out.replace(/__([^_]+)__/g, '$1');
    out = out.replace(/_([^_]+)_/g, '$1');
    out = out.replace(/`+/g, '');
    // Normalize bullets: convert leading '-' or '*' to '• '
    out = out.replace(/^\s*[\*-]\s+/gm, '• ');
    // Collapse excessive spaces
    out = out.replace(/[ \t]+/g, ' ');
    return out.trim();
  };

  // Helper function to format content for UI display with proper structure
  // Keeps markdown formatting but adds proper line breaks for structure
  const formatContentForUI = (contentText) => {
    if (!contentText) return 'No content available';
    
    // Clean the content first
    const cleanedContent = sanitizePlainText(cleanContentText(contentText));
    
    // Add proper grammatical structure and line breaks
    let result = cleanedContent;
    
    // Fix cases where number marker is separated from its text by one or more line breaks
    result = result.replace(/(\d+\.)\s*(?:\r?\n)+\s+/g, '$1 ');

    // Ensure each numbered item starts on a new line
    // Handles "1. A 2. B" and similar compact forms
    result = result
      .replace(/(\d+\.\s+[^,]*?),\s*(?=\d+\.)/g, '$1\n') // split when comma-separated
      .replace(/([^\n])\s*(\d+\.\s+)/g, '$1\n$2');       // split when just spaced
    
    // Add line break after the last numbered point if it's followed by text
    // Pattern: "3. Point. Some text" -> "3. Point.\n\nSome text"
    result = result.replace(/(\d+\.\s+[^.]*\.)\s*([A-Z])/g, '$1\n$2');
    
    // Fix cases where bullet marker is separated from its text by one or more line breaks
    result = result.replace(/(•)\s*(?:\r?\n)+\s+/g, '$1 ');

    // Ensure each bullet starts on its own line
    // Split comma-separated bullets and inline bullets
    result = result
      .replace(/(•\s+[^•]*?),\s*(?=•)/g, '$1\n') // comma-separated
      .replace(/(?<!\n)\s*•\s+/g, '\n• ');       // inline bullets
    
    // Add line break before bullet points if they're in a sentence
    // Pattern: "include: • Point" -> "include:\n• Point"
    result = result.replace(/([a-z]):\s*(•)/g, '$1:\n$2');
    
    // Clean up the result
    result = result.trim();
    
    // Remove excessive empty lines (max 2 consecutive)
    result = result.replace(/\n{3,}/g, '\n\n');
    
    return result;
  };

  // Helper function to format content for all social media platforms
  // Removes all markdown formatting while maintaining structure and readability
  const formatContentForSocialMedia = (contentText) => {
    if (!contentText) return 'No content available';
    
    // Clean the content first
    const cleanedContent = sanitizePlainText(cleanContentText(contentText));
    
    // Already sanitized above
    let processedContent = cleanedContent;
    
    // Add proper grammatical structure and line breaks
    let result = processedContent;
    
    // Fix cases where number marker is separated from its text by one or more line breaks
    result = result.replace(/(\d+\.)\s*(?:\r?\n)+\s+/g, '$1 ');

    // Ensure each numbered item starts on a new line
    result = result
      .replace(/(\d+\.\s+[^,]*?),\s*(?=\d+\.)/g, '$1\n\n')  // comma-separated
      .replace(/([^\n])\s*(\d+\.\s+)/g, '$1\n\n$2');         // inline
    
    // Add line break after the last numbered point if it's followed by text
    // Pattern: "3. Point. Some text" -> "3. Point.\n\nSome text"
    result = result.replace(/(\d+\.\s+[^.]*\.)\s*([A-Z])/g, '$1\n\n$2');
    
    // Fix cases where bullet marker is separated from its text by one or more line breaks
    result = result.replace(/(•)\s*(?:\r?\n)+\s+/g, '$1 ');

    // Ensure each bullet starts on its own line
    result = result
      .replace(/(•\s+[^•]*?),\s*(?=•)/g, '$1\n') // comma-separated
      .replace(/(?<!\n)\s*•\s+/g, '\n• ');       // inline bullets
    
    // Add line break before bullet points if they're in a sentence
    // Pattern: "include: • Point" -> "include:\n• Point"
    result = result.replace(/([a-z]):\s*(•)/g, '$1:\n$2');
    
    // Clean up the result
    result = result.trim();
    
    // Remove excessive empty lines (max 2 consecutive)
    result = result.replace(/\n{3,}/g, '\n\n');
    
    return result;
  };

  // Twitter/X char limit helpers for chat interface
  const getChatCurrentCharCount = () => {
    try {
      const base = currentContent?.content_text || '';
      return formatContentForSocialMedia(base).length;
    } catch (_) { return 0; }
  };
  const isChatOverTwitterLimit = selectedPlatform === 'twitter' && getChatCurrentCharCount() > 280;

  // Per-message helpers
  const isTwitterOverLimitFor = (text) => {
    try { return selectedPlatform === 'twitter' && formatContentForSocialMedia(text || '').length > 280; } catch (_) { return false; }
  };
  const getTwitterCharCountFor = (text) => {
    try { return formatContentForSocialMedia(text || '').length; } catch (_) { return 0; }
  };

  const platforms = [
    { value: 'linkedin', label: 'LinkedIn', color: 'bg-blue-600', directPublish: true },
    { value: 'twitter', label: 'X (Twitter)', color: 'bg-gray-900', directPublish: true },
    { value: 'instagram', label: 'Instagram', color: 'bg-pink-600', directPublish: false },
    { value: 'facebook', label: 'Facebook', color: 'bg-blue-700', directPublish: false }
  ];



  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  // Save messages to localStorage whenever messages change
  useEffect(() => {
    try {
      localStorage.setItem('simbli_chat_messages', JSON.stringify(messages));
    } catch (error) {
      console.error('Error saving chat history:', error);
    }
  }, [messages]);

  // Save publish success states to localStorage whenever they change
  useEffect(() => {
    try {
      localStorage.setItem('simbli_publish_success_map', JSON.stringify(publishSuccessMap));
    } catch (error) {
      console.error('Error saving publish success states:', error);
    }
  }, [publishSuccessMap]);

  // Fetch LinkedIn profile once for previews
  useEffect(() => {
    const token = localStorage.getItem('access-token');
    if (!token) return;
    const headers = { Authorization: `Bearer ${token}` };
    axios.get('/auth/social-connections', { headers }).then((resp) => {
      const list = Array.isArray(resp.data) ? resp.data : [];
      const li = list.find((c) => (c?.platform || '').toString().toLowerCase() === 'linkedin');
      console.log('LinkedIn profile data:', li?.profile_info);
      if (li?.profile_info) setLinkedinProfile(li.profile_info);
    }).catch(() => {});
  }, []);

  // Clean up blob URLs after messages are updated
  useEffect(() => {
    // No-op: we purposely keep blob URLs alive while message is visible.
    // Periodically clean old cached images.
    imageCache.cleanup(CHAT_IMAGE_TTL_MS).catch(() => {});
  }, [messages]);

  // Restore user-uploaded images from IndexedDB on mount (after refresh)
  useEffect(() => {
    const restoreAllUserImagesFromCache = async () => {
      try {
        const withImages = (messages || []).filter((m) => m?.type === 'user' && m?.hasImage && m?.imageKey);
        if (withImages.length === 0) return;
        const updated = await Promise.all(
          withImages.map(async (m) => {
            try {
              const blob = await imageCache.get(m.imageKey);
              if (!blob) return null;
              const url = URL.createObjectURL(blob);
              return { id: m.id, url };
            } catch (_) { return null; }
          })
        );
        const map = new Map(updated.filter(Boolean).map((r) => [r.id, r.url]));
        if (map.size > 0) {
          setMessages((prev) => prev.map((m) => map.has(m.id) ? { ...m, imageUrl: map.get(m.id) } : m));
        }
      } catch (_) {}
    };
    restoreAllUserImagesFromCache();
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Fallback: if a user message image fails to load, try to restore from cache
  const handleUserImageError = async (message) => {
    try {
      if (!message?.imageKey) return;
      const blob = await imageCache.get(message.imageKey);
      if (!blob) return;
      const url = URL.createObjectURL(blob);
      setMessages((prev) => prev.map((m) => m.id === message.id ? { ...m, imageUrl: url } : m));
    } catch (_) {}
  };

  const handleSendMessage = async () => {
    if (!input.trim() || loading) return;

    // Store image data before clearing state
    const currentUploadedImage = uploadedImage;
    const currentImagePreview = imagePreview;

    // Persist user image to IndexedDB so it survives refresh; tag message with key
    let imageKey = null;
    if (currentUploadedImage) {
      try {
        imageKey = generateImageKey();
        await imageCache.put(imageKey, currentUploadedImage);
      } catch (_) { /* ignore */ }
    }

    const userMessage = {
      id: Date.now(),
      type: 'user',
      content: input,
      timestamp: new Date().toISOString(),
      hasImage: !!currentUploadedImage,
      imageUrl: currentImagePreview,
      imageKey
    };
    


    setMessages(prev => [...prev, userMessage]);
    setInput('');
    setLoading(true);
    // Don't reset publishSuccessMap - keep previous success states
    setCopiedUrl(false); // Reset copy state
    setPublishing(false); // Reset publishing state

    // Clear image preview immediately when user submits
    setUploadedImage(null);
    setImagePreview(null);
    
    // Don't revoke the URL immediately - let the image render first
    // We'll clean it up after the message is displayed

    try {
      // Store input before clearing for the API call
      const userInput = input || userMessage.content;
      
      let response;
      
      // Check if we have an image uploaded - if so, use image analysis API
      if (currentUploadedImage) {
        setAnalyzingImage(true);
        
        // Create FormData for image analysis
        const formData = new FormData();
        formData.append('image', currentUploadedImage);
        formData.append('user_prompt', userInput);
        formData.append('platform', selectedPlatform);
        if (currentSessionId && /^\d+$/.test(String(currentSessionId))) {
          formData.append('session_id', String(currentSessionId));
        }

        // Send to image analysis API (use authenticated route when logged in)
        const isLoggedIn = Boolean(localStorage.getItem('access-token'));
        response = await axios.post(
          isLoggedIn ? '/chat/analyze-image' : '/chat/analyze-image-public',
          formData,
          {
            headers: {
              'Content-Type': 'multipart/form-data',
            },
          }
        );
        
        // Image already cleared above, just stop analyzing
        setAnalyzingImage(false);
        
        if (response.data.success) {
          // Add AI response with analysis
          const aiMessage = {
            id: Date.now() + 1,
            type: 'ai',
            content: response.data.image_analysis,
            timestamp: new Date().toISOString(),
            messageType: 'image_analysis', // Mark this as image analysis
            suggestions: [
              'Create a LinkedIn post based on this analysis',
              'Generate relevant hashtags for this image',
              'Suggest content ideas for different platforms',
              'Analyze another image',
              'Ask for specific content recommendations'
            ],
            // Store the image analysis context
            imageAnalysisContext: {
              hasImage: true,
              userPrompt: userInput,
              platform: selectedPlatform,
              sessionId: currentSessionId
            }
          };

          // Store this message in localStorage for persistence
          try {
            const existingMessages = JSON.parse(localStorage.getItem('simbli_chat_messages') || '[]');
            const updatedMessages = [...existingMessages, aiMessage];
            localStorage.setItem('simbli_chat_messages', JSON.stringify(updatedMessages));
          } catch (error) {
            console.error('Failed to store image analysis in localStorage:', error);
          }

          // If backend returned a new session_id, capture it so subsequent messages link to it
          try {
            if (response?.data?.session_id && String(response.data.session_id).length > 0) {
              setCurrentSessionId(String(response.data.session_id));
            }
          } catch {}

          setMessages(prev => [...prev, aiMessage]);
        } else {
          // Handle error response
          const errorMessage = {
            id: Date.now() + 1,
            type: 'error',
            content: response.data.image_analysis || 'Failed to analyze image. Please try again.',
            timestamp: new Date().toISOString(),
            messageType: 'chat'
          };
          
          setMessages(prev => [...prev, errorMessage]);
        }
      } else {
        // Regular chat - use Groq API
        // Find the most recent image analysis message in the conversation
        const lastImageAnalysis = [...messages].reverse().find(
          (m) => m?.messageType === 'image_analysis' && m?.imageAnalysisContext?.hasImage
        );
        const hasImageAnalysisContext = Boolean(lastImageAnalysis);
        
        // If we have image analysis context, include it in the request
        const requestData = {
          message: userInput,
          session_id: currentSessionId
        };
        
        // Only attach image analysis when the user's prompt refers to the image/analysis explicitly
        const wantsImageContext = hasImageAnalysisContext && /\b(image|photo|picture|analysis|above analysis|this analysis|analyze)/i.test(userInput || '');
        if (wantsImageContext) {
          requestData.image_analysis_context = {
            has_image: true,
            user_prompt: lastImageAnalysis.imageAnalysisContext.userPrompt,
            platform: lastImageAnalysis.imageAnalysisContext.platform,
            analysis_content: lastImageAnalysis.content
          };
        }
        response = await axios.post('/chat/message', requestData);

      const chatResponse = response.data;
      
      // Update session ID if it's a new session
      if (!currentSessionId && chatResponse.session_id) {
        setCurrentSessionId(chatResponse.session_id);
      }

      // Store suggestions with the message
      const messageSuggestions = chatResponse.suggestions || [];

      // Handle different response types
      if (chatResponse.message_type === 'content' && chatResponse.generated_content) {
        // Content was generated - display as content message
        const generatedContent = chatResponse.generated_content;
        
        // Check if this is an image regeneration (update existing message)
        const isImageRegeneration = userInput.toLowerCase().includes('regenerate image') || 
                                  userInput.toLowerCase().includes('new image') ||
                                  userInput.toLowerCase().includes('different image') ||
                                  userInput.toLowerCase().includes('change image');
        
        if (isImageRegeneration) {
          // For image regeneration, create a NEW content message with the same text but new image
          const regeneratedContent = {
            ...generatedContent,
            // Ensure we have the exact same text and hashtags from the original content
            content_text: generatedContent.content_text || 'Content text not available',
            hashtags: generatedContent.hashtags || [],
            // The image_url is already updated in generatedContent
            isRegenerated: true // Mark this as regenerated content
          };
          
          const aiMessage = {
            id: Date.now() + 1,
            type: 'ai',
            content: regeneratedContent,
            timestamp: new Date().toISOString(),
            messageType: 'content',
            suggestions: messageSuggestions
          };

          setMessages(prev => [...prev, aiMessage]);
          setCurrentContent(regeneratedContent);
          setEditedContent(regeneratedContent.content_text || 'Content generation error - please try again');
          setEditedHashtags(regeneratedContent.hashtags || []);
        } else {
          // Regular content generation
          const aiMessage = {
            id: Date.now() + 1,
            type: 'ai',
            content: generatedContent,
            timestamp: new Date().toISOString(),
            messageType: 'content',
            suggestions: messageSuggestions
          };

          setMessages(prev => [...prev, aiMessage]);
          setCurrentContent(generatedContent);
          setEditedContent(generatedContent.content_text || 'Content generation error - please try again');
          setEditedHashtags(generatedContent.hashtags || []);
        }
      } else {
        // Regular chat response
        const aiMessage = {
          id: Date.now() + 1,
          type: 'ai',
          content: chatResponse.content,
          timestamp: new Date().toISOString(),
          messageType: 'chat',
          suggestions: messageSuggestions
        };

        setMessages(prev => [...prev, aiMessage]);
        }
      }
    } catch (error) {
      console.error('Chat error:', error);
      
      // Add error message to chat
      let errorContent = 'Sorry, I encountered an error while processing your message. Please try again.';
      
      if (error.response?.status === 503 && error.response.data?.detail?.includes('Image analysis service')) {
        errorContent = 'Image analysis service is currently unavailable. Please check your Gemini API configuration or try again later.';
      } else if (error.message === 'User not authenticated. Please log in to use the chat.') {
        errorContent = 'Please log in to use the chat. You need to be authenticated to send messages.';
      } else if (error.response?.status === 401) {
        errorContent = 'Authentication failed. Please log in again.';
      } else if (error.response?.status === 500) {
        errorContent = 'Server error. Please try again later.';
      } else if (error.response?.status === 400) {
        errorContent = error.response.data?.detail || 'Invalid request. Please check your input and try again.';
      }
      
      const errorMessage = {
        id: Date.now() + 1,
        type: 'error',
        content: errorContent,
        timestamp: new Date().toISOString(),
        messageType: 'chat',
        suggestions: []
      };
      setMessages(prev => [...prev, errorMessage]);
      
      // Image already cleared above, just stop analyzing if needed
      if (currentUploadedImage) {
        setAnalyzingImage(false);
      }
    } finally {
      setLoading(false);
    }
  };

  const handleImageUpload = async (file) => {
    if (!currentContent) {
      return;
    }

    // Create a preview URL for immediate display
    const previewUrl = URL.createObjectURL(file);
    
    // Update currentContent immediately with preview
    setCurrentContent(prev => ({
      ...prev,
      image_url: previewUrl
    }));
    
    // Update the message in the messages array to show the uploaded image immediately
    setMessages(prev => prev.map(msg => 
      msg.type === 'ai' && msg.content.id === currentContent.id 
        ? { ...msg, content: { ...msg.content, image_url: previewUrl } }
        : msg
    ));

    // Upload to server
    const formData = new FormData();
    formData.append('file', file);

    try {
      const response = await axios.post(`/content/upload-image/${currentContent.id}`, formData);
      
      // Update with actual server URL
      const serverUrl = response.data.image_url;
      setCurrentContent(prev => ({
        ...prev,
        image_url: serverUrl
      }));
      
      // Update messages with server URL
      setMessages(prev => prev.map(msg => 
        msg.type === 'ai' && msg.content.id === currentContent.id 
          ? { ...msg, content: { ...msg.content, image_url: serverUrl } }
          : msg
      ));

    } catch (error) {
      // Revert to original image on error
      setCurrentContent(prev => ({
        ...prev,
        image_url: currentContent.image_url
      }));
    }
  };

  // Function to handle image file selection for analysis
  const handleImageFileSelect = (file) => {
    if (file && file.type.startsWith('image/')) {
      setUploadedImage(file);
      const previewUrl = URL.createObjectURL(file);
      setImagePreview(previewUrl);
      // Don't clear input - let user type their prompt
    }
  };

  const handleGenerateImage = async () => {
    if (!currentContent) {
      return;
    }

    try {
      const response = await axios.post(`/content/generate-image?content_id=${currentContent.id}`);
      setCurrentContent(prev => ({
        ...prev,
        image_url: response.data.image_url
      }));
    } catch (error) {
      // Handle error silently
    }
  };

  const handleRegenerateImage = async (contentId) => {
    if (regeneratingContentId) return;
    setRegeneratingContentId(contentId);
    try {
      // Collect recent image analysis (if any) to guide regeneration
      const lastImageAnalysis = [...messages].reverse().find(
        (m) => m?.messageType === 'image_analysis' && m?.imageAnalysisContext?.hasImage
      );
      const analysisText = lastImageAnalysis?.content || null;
      const body = {
        analysis: analysisText,
        platform: selectedPlatform,
        content_text: (messages.find(m => m.type === 'ai' && m.content?.id === contentId)?.content?.content_text) || currentContent?.content_text || ''
      };
      const response = await axios.post(`/content/generate-image?content_id=${contentId}`, body);
      
      // Update the message in the messages array
      setMessages(prev => prev.map(msg => 
        msg.type === 'ai' && msg.content.id === contentId 
          ? { ...msg, content: { ...msg.content, image_url: response.data.image_url, isRegenerated: true } }
          : msg
      ));
      
      // Update currentContent if it's the same
      if (currentContent?.id === contentId) {
        setCurrentContent(prev => ({
          ...prev,
          image_url: response.data.image_url,
          isRegenerated: true
        }));
      }
      // Record regeneration for consistent badge display
      setRegeneratedMark(contentId);
    } catch (error) {
      // Handle error silently
    } finally {
      setRegeneratingContentId(null);
    }
  };

  const handlePublish = async () => {
    if (!currentContent || publishing) return; // Prevent multiple clicks

    // Guard: Block publish for X (Twitter) if content exceeds 280 chars
    try {
      const formattedForCount = formatContentForSocialMedia(currentContent.content_text || '');
      if (selectedPlatform === 'twitter' && formattedForCount.length > 280) {
        return; // UI buttons are disabled already; this is a safety guard
      }
    } catch (_) {}

    setPublishing(true); // Start loading state

    try {
      // Ensure platform is connected before publishing
      const ok = await promptConnectIfNeeded(selectedPlatform);
      if (!ok) { setPublishing(false); return; }
      // For all social media platforms, format content to plain text while maintaining structure
      const formattedContent = {
        ...currentContent,
        content_text: formatContentForSocialMedia(currentContent.content_text)
      };

      // Try direct publishing first (using public endpoint for testing)
      const response = await axios.post(`/content/publish/${selectedPlatform}/${currentContent.id}`, {
        // Send the formatted content for all platforms
        formatted_content: formattedContent
      });
      
      if (response.data.success) {
        // Successfully published directly - show UI success message
        setPublishSuccessMap(prev => ({
          ...prev,
          [currentContent.id]: {
            ...prev[currentContent.id], // Keep existing platform states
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
        // Platform not supported for direct publishing, redirect to manual publish
        if (response.data.publish_url) {
          window.open(response.data.publish_url, '_blank');
        }
      }
    } catch (error) {
      console.error('Publishing error:', error);
      
      if (error.response?.status === 400 && error.response.data.detail?.includes('not connected')) {
        // LinkedIn not connected - handle silently or show fallback
      } else if (error.response?.status === 401 && error.response.data.detail?.includes('token expired')) {
        // Token expired - handle silently or show fallback  
      } else {
        // Fallback to manual publishing
        try {
          const fallbackResponse = await axios.get(`/content/platforms/${selectedPlatform}/publish-url`);
          const publishUrl = fallbackResponse.data.publish_url;
          window.open(publishUrl, '_blank');
        } catch (fallbackError) {
          // Handle error silently
        }
      }
    } finally {
      setPublishing(false); // End loading state
    }
  };

  const handleSchedule = async () => {
    if (!currentContent || scheduling || !scheduleDate || !scheduleTime) return;

    // Guard: Block schedule for X (Twitter) if content exceeds 280 chars
    try {
      const formattedForCount = formatContentForSocialMedia(currentContent.content_text || '');
      if (selectedPlatform === 'twitter' && formattedForCount.length > 280) {
        return; // UI should also disable button; this is safety
      }
    } catch (_) {}

    setScheduling(true);

    try {
      // Ensure platform is connected before scheduling
      const ok = await promptConnectIfNeeded(selectedPlatform);
      if (!ok) { setScheduling(false); return; }
      // Combine date and time into ISO string
      const scheduledDateTime = `${scheduleDate}T${scheduleTime}:00`;
      
      // For all social media platforms, format content to plain text while maintaining structure
      const formattedContent = {
        ...currentContent,
        content_text: formatContentForSocialMedia(currentContent.content_text)
      };
      let response;
      if (reschedulePostId) {
        // Reschedule existing scheduled post
        response = await axios.put(`/content/scheduled/${reschedulePostId}/reschedule`, {
          scheduled_time: scheduledDateTime,
          timezone: 'Asia/Kolkata'
        });
      } else {
        // Create a new schedule
        response = await axios.post(`/content/schedule/${selectedPlatform}/${currentContent.id}`, {
          content_id: currentContent.id,
          scheduled_time: scheduledDateTime,
          timezone: 'Asia/Kolkata',
          // Send the formatted content for all platforms
          formatted_content: formattedContent
        });
      }

      // Show success message
      setPublishSuccessMap(prev => ({
        ...prev,
        [currentContent.id]: {
          ...prev[currentContent.id], // Keep existing platform states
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
            // Preserve or set scheduledPostId for future reschedule/unschedule actions
            scheduledPostId: reschedulePostId || response.data.id || (prev[currentContent.id]?.[selectedPlatform]?.scheduledPostId)
          }
        }
      }));

      // Close modal and reset form
      setShowScheduleModal(false);
      setScheduleDate('');
      setScheduleTime('');
      setReschedulePostId(null);
      
    } catch (error) {
      console.error('Scheduling error:', error);
      // You could show an error message here
    } finally {
      setScheduling(false);
    }
  };

  const openScheduleModal = async (content) => {
    setCurrentContent(content);
    // Ensure platform is connected; if not, route to social tab
    const ok = await promptConnectIfNeeded(selectedPlatform);
    if (!ok) return;
    setShowScheduleModal(true);
    // If already scheduled for this platform, prefill and set reschedule mode
    const schedEntry = publishSuccessMap[content.id]?.[selectedPlatform];
    if (schedEntry?.isScheduled && schedEntry?.scheduledTime) {
      try {
        const date = new Date(schedEntry.scheduledTime);
        setScheduleDate(date.toISOString().split('T')[0]);
        setScheduleTime(date.toTimeString().slice(0, 5));
      } catch (_) {}
      setReschedulePostId(schedEntry.scheduledPostId || null);
    } else {
      setReschedulePostId(null);
    }
    // Load suggested times
    try {
      const response = await axios.get('/content/schedule/suggested-times');
      setSuggestedTimes(response.data.suggested_times);
    } catch (error) {
      console.error('Failed to load suggested times:', error);
    }
  };

  const handleUnschedule = async (contentId) => {
    try {
      const entry = publishSuccessMap[contentId]?.[selectedPlatform];
      const scheduledPostId = entry?.scheduledPostId;
      if (!scheduledPostId) return;
      await axios.delete(`/content/scheduled/${scheduledPostId}`);
      // Remove the scheduled state entry entirely so initial state shows again
      setPublishSuccessMap(prev => {
        const next = { ...prev };
        const perContent = { ...(next[contentId] || {}) };
        delete perContent[selectedPlatform];
        if (Object.keys(perContent).length === 0) {
          delete next[contentId];
        } else {
          next[contentId] = perContent;
        }
        return next;
      });
      // Reset modal state if open
      setShowScheduleModal(false);
      setReschedulePostId(null);
    } catch (error) {
      console.error('Unschedule error:', error);
    }
  };

  const handleSuggestedTimeClick = (suggestedTime) => {
    const date = new Date(suggestedTime);
    const localISODate = date.toISOString().split('T')[0]; // YYYY-MM-DD
    const localISOTime = date.toTimeString().slice(0, 5); // HH:MM
    
    setScheduleDate(localISODate);
    setScheduleTime(localISOTime);
    setSelectedSuggestedTime(suggestedTime);
  };

  const handleSaveChanges = async () => {
    if (!currentContent) return;

    try {
      const response = await axios.put(`/content/${currentContent.id}`, {
        content_text: editedContent,
        hashtags: editedHashtags
      });

      setCurrentContent(response.data);
      
      // Update the message in the messages array
      setMessages(prev => prev.map(msg => 
        msg.type === 'ai' && msg.content.id === currentContent.id 
          ? { 
              ...msg, 
              content: { 
                ...msg.content, 
                content_text: editedContent,
                hashtags: editedHashtags
              } 
            }
          : msg
      ));
      
      setEditingContent(false);
    } catch (error) {
      // Handle error silently
    }
  };

  const addHashtag = (hashtag) => {
    if (!editedHashtags.includes(hashtag)) {
      setEditedHashtags(prev => [...prev, hashtag]);
    }
  };

  const removeHashtag = (hashtag) => {
    setEditedHashtags(prev => prev.filter(h => h !== hashtag));
  };

  // Spinner component for loading state
  const LoadingSpinner = ({ size = 'w-4 h-4' }) => (
    <div className={`animate-spin rounded-full ${size} border-2 border-[#79DB79] border-t-transparent`}></div>
  );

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

  // LinkedIn-style preview header (avatar + name + intro)
  const LinkedInPostPreview = ({ post }) => {
    const extractAvatar = (profile) => {
      try {
        // Try multiple possible fields for profile picture URL
        const url = profile?.profile_picture_url || profile?.picture || profile?.profile_image_url || null;
        console.log('LinkedIn avatar extraction:', { profile, url });
        return url;
      } catch (_) { return null; }
    };
    const displayName = (() => {
      // Prefer LinkedIn provided name; do not fall back to Astra login name unless nothing present
      if (linkedinProfile?.name) return linkedinProfile.name;
      const first = linkedinProfile?.localizedFirstName || linkedinProfile?.firstName || '';
      const last = linkedinProfile?.localizedLastName || linkedinProfile?.lastName || '';
      const combined = `${first} ${last}`.trim();
      if (combined) return combined;
      // If profile has email-based login only, show generic "LinkedIn Member"
      return 'LinkedIn Member';
    })();
    const intro = linkedinProfile?.headline || linkedinProfile?.localizedHeadline || 'Sharing on LinkedIn';
    const initial = (displayName || 'U').trim().charAt(0).toUpperCase();
    const avatarUrl = extractAvatar(linkedinProfile);

    return (
      <div className="rounded-xl overflow-hidden border border-[#1D2027]" style={{ background: '#121318' }}>
        {/* Header */}
        <div className="flex items-start p-4">
          {avatarUrl ? (
            <img src={avatarUrl} alt={displayName} className="w-10 h-10 rounded-full border border-[#1D2027]" />
          ) : (
            <div className="w-10 h-10 rounded-full flex items-center justify-center text-black font-semibold border border-[#1D2027]" style={{ background: 'linear-gradient(180deg, #7EDD7E 0%, #57C957 100%)' }}>
              {initial}
            </div>
          )}
          <div className="ml-3">
            <div className="text-sm font-semibold text-gray-100">{displayName}</div>
            <div className="text-xs text-gray-400">{intro}</div>
          </div>
        </div>
        {/* Body */}
        <div className="px-4 pb-4">
          <div className="text-gray-200 leading-relaxed mb-3">
            <MarkdownRenderer enableInline={false} content={formatContentForUI(post.content_text) || 'No content text available'} />
          </div>
          {Array.isArray(post.hashtags) && post.hashtags.length > 0 && (
            <div className="flex flex-wrap gap-2 mb-3">
              {post.hashtags.map((hashtag, index) => (
                <span key={index} className="inline-flex items-center px-3 py-1 bg-[#1D2027] text-[#79DB79] text-sm rounded-full border border-[#1D2027]">
                  <span className="mr-1">#</span>
                  {String(hashtag).replace('#', '')}
                </span>
              ))}
            </div>
          )}
          {post.image_url && (
            <div className="rounded-xl overflow-hidden border border-[#1D2027]">
              <img
                src={post.image_url.startsWith('http') ? post.image_url : `http://localhost:8000${post.image_url}`}
                alt="Preview"
                className="w-full h-auto"
              />
            </div>
          )}
        </div>
      </div>
    );
  };

  const clearChatHistory = async () => {
    // Clear local UI state and caches
    setMessages([]);
    setCurrentContent(null);
    setPublishSuccessMap({});
    setEditingContent(false);
    localStorage.removeItem('simbli_chat_messages');
    localStorage.removeItem('simbli_publish_success_map');

    // Also reset backend session so future messages don't reuse old context
    try {
      const token = localStorage.getItem('access-token');
      const headers = token ? { Authorization: `Bearer ${token}` } : {};
      let newSessionId = null;

      if (currentSessionId) {
        try {
          const resp = await axios.delete(`/chat/sessions/${currentSessionId}`, { headers });
          newSessionId = resp?.data?.new_session_id || null;
        } catch (_) {
          // ignore and fall back to creating a new session
        }
      }

      if (!newSessionId) {
        try {
          const createResp = await axios.post('/chat/sessions', {}, { headers });
          newSessionId = createResp?.data?.id || createResp?.data?.session_id || null;
        } catch (_) {
          // If creation fails, leave session unset; backend will create one on next message
        }
      }

      if (newSessionId) {
        setCurrentSessionId(String(newSessionId));
      } else {
        setCurrentSessionId(null);
      }
    } catch (_) {
      setCurrentSessionId(null);
    }
  };

  const handleCopyUrl = async (url) => {
    try {
      await navigator.clipboard.writeText(url);
      setCopiedUrl(true);
      // Reset the copy state after 2 seconds
      setTimeout(() => setCopiedUrl(false), 2000);
    } catch (err) {
      console.error('Failed to copy URL:', err);
      // Fallback for older browsers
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

  // Copy AI message content (chat/content/image-analysis) to clipboard
  const handleCopyMessageContent = async (msg) => {
    try {
      let textToCopy = '';
      if (typeof msg?.content === 'string') {
        textToCopy = msg.content;
      } else if (msg?.content && (msg.content.content_text || Array.isArray(msg.content.hashtags))) {
        const baseText = msg.content.content_text || '';
        const hashtags = Array.isArray(msg.content.hashtags) ? msg.content.hashtags : [];
        const normalizedTags = hashtags.map((h) => (String(h).startsWith('#') ? String(h) : `#${String(h)}`)).join(' ');
        textToCopy = `${baseText}${normalizedTags ? `\n\n${normalizedTags}` : ''}`;
      } else {
        // Fallback to safe string
        textToCopy = typeof msg?.content !== 'undefined' ? String(msg.content) : '';
      }

      await navigator.clipboard.writeText(textToCopy);
      setCopiedMessageId(msg?.id ?? null);
      setTimeout(() => setCopiedMessageId(null), 1500);
    } catch (err) {
      // Silently ignore
    }
  };

  const removeUploadedImage = () => {
    setUploadedImage(null);
    setImagePreview(null);
    if (imagePreview) {
      URL.revokeObjectURL(imagePreview);
    }
  };

  // Handler for opening edit modal
  const handleOpenEditModal = (content) => {
    setModalEditingContent(content);
    setShowEditModal(true);
  };

  // Handler for closing edit modal
  const handleCloseEditModal = () => {
    setShowEditModal(false);
    setModalEditingContent(null);
  };

  // Handler for updating content from edit modal
  const handleContentUpdate = (updatedContent) => {
    // Update the message in the messages array
    setMessages(prev => prev.map(msg => 
      msg.type === 'ai' && msg.content.id === updatedContent.id 
        ? { ...msg, content: updatedContent }
        : msg
    ));
    
    // Update currentContent if it's the same
    if (currentContent?.id === updatedContent.id) {
      setCurrentContent(updatedContent);
    }
  };



  return (
    <div className="w-full relative">
      {/* Hidden File Input for Content Image Upload */}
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

      {/* Hidden File Input for Image Analysis */}
      <input
        type="file"
        ref={imageAnalysisFileInputRef}
        onChange={(e) => {
          if (e.target.files[0]) {
            handleImageFileSelect(e.target.files[0]);
          }
        }}
        accept="image/*"
        className="hidden"
      />


      
      {/* Markdown Content Styles */}
      <style>{`
        .markdown-content h1 {
          font-size: 1.5rem;
          font-weight: 700;
          color: #e5e7eb;
          margin-bottom: 1rem;
          border-bottom: 1px solid #1D2027;
          padding-bottom: 0.5rem;
        }
        .markdown-content h2 {
          font-size: 1.25rem;
          font-weight: 700;
          color: #e5e7eb;
          margin-bottom: 0.75rem;
        }
        .markdown-content h3 {
          font-size: 1.125rem;
          font-weight: 600;
          color: #e5e7eb;
          margin-bottom: 0.5rem;
        }
        .markdown-content strong {
          font-weight: 700 !important;
          color: #e5e7eb !important;
          font-size: inherit;
          /*background-color: rgba(59, 130, 246, 0.1) !important;*/
          padding: 0.125rem 0.25rem !important;
          border-radius: 0.25rem !important;
        }
        .markdown-content em {
          font-style: italic !important;
          color: #d1d5db !important;
          font-size: inherit;
          /*background-color: rgba(156, 163, 175, 0.1) !important;*/
          padding: 0.125rem 0.25rem !important;
          border-radius: 0.25rem !important;
        }
        .markdown-content p {
          margin-bottom: 0.75rem;
          line-height: 1.6;
        }
        .markdown-content br {
          margin-bottom: 0.5rem;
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
          color: #79DB79;
          min-width: 2rem;
          flex-shrink: 0;
        }
        .markdown-content .list-item .bullet {
          color: #79DB79;
          font-size: 1.125rem;
          margin-top: 0.125rem;
          flex-shrink: 0;
        }
        .markdown-content .list-item .content {
          color: #d1d5db;
          line-height: 1.6;
          flex: 1;
        }
        
        /* Additional list styling for better spacing */
        .markdown-content ol {
          list-style: none;
          padding-left: 0;
          margin: 0.75rem 0;
        }
        
        .markdown-content ul {
          list-style: none;
          padding-left: 0;
          margin: 0.75rem 0;
        }
        
        .markdown-content li {
          margin-bottom: 0.5rem;
        }
        
        /* Ensure numbered lists have proper spacing */
        .markdown-content .list-item.numbered {
          gap: 0.75rem;
          margin-bottom: 0.75rem;
          padding: 0.5rem 0;
          border-bottom: 1px solid #1D2027;
        }
        
        .markdown-content .list-item.numbered:last-child {
          border-bottom: none;
        }
        
        /* Ensure bulleted lists have proper spacing */
        .markdown-content .list-item.bulleted {
          gap: 0.75rem;
          margin-bottom: 0.75rem;
          padding: 0.5rem 0;
          border-bottom: 1px solid #1D2027;
        }
        
                 .markdown-content .list-item.bulleted:last-child {
           border-bottom: none;
         }
         
                   /* Typing Animation for Welcome Message */
          .typing-animation {
            overflow: hidden;
            white-space: nowrap;
            animation: typing 2s steps(40, end);
          }
          
          @keyframes typing {
            from { width: 0; }
            to { width: 100%; }
          }
       `}</style>
      
      {/* Chat Messages Container */}
      <div className="p-4 md:p-6 pb-28 md:pb-4">
        {/* Clear Chat Button - Show when there are messages */}
        {messages.length > 0 && (
          <div className="flex justify-start mb-4">
            <button
              onClick={clearChatHistory}
              className="flex items-center space-x-2 px-3 py-1.5 text-xs text-gray-400 hover:text-red-400 hover:bg-red-900/20 rounded-lg transition-all duration-200 border border-[#1D2027] hover:border-red-900/40"
              title="Clear chat history"
            >
              <X className="w-3 h-3" />
              <span>Clear Chat</span>
            </button>
          </div>
        )}
        
        {messages.length === 0 ? (
            <div className="text-center text-gray-300 py-16">
              <div className="w-16 h-16 mx-auto mb-4 bg-[#1D2027] backdrop-blur-sm rounded-full flex items-center justify-center shadow-lg">
                <img src="/Astra.png" alt="Astra" className="w-12 h-10" />
              </div>
              
                             {/* Personalized Welcome Message - Professional Typing Animation */}
               <div className="mb-4 text-center">
                 <div className="inline-flex flex-col items-center space-y-2">
                   <div className="flex items-center space-x-2">
                     <span className="text-lg text-gray-300 font-medium typing-animation">
                       Hi {user?.name || user?.username || 'there'}!
                     </span>
                   </div>
                    <h3 className="text-lg font-bold text-gray-100 tracking-tight">
                     Welcome to Astra
                   </h3>
                 </div>
               </div>
               
               <p className="text-gray-300 text-sm leading-relaxed max-w-md mx-auto">
                 Your Social Media Content Creation Assistant
               </p>
              <p className="text-gray-400 text-xs mt-2 max-w-md mx-auto">
                Start a conversation to create amazing social media content with perfect hashtags and strategy.
              </p>
            </div>
          ) : (
            <div className="space-y-6">
              {messages.map((message) => (
                <div
                  key={message.id}
                  className={`flex ${message.type === 'user' ? 'justify-end' : 'justify-start'}`}
                >
                  <div
                    className={`max-w-[88vw] sm:max-w-xl md:max-w-2xl px-4 md:px-6 py-3 md:py-4 rounded-2xl shadow-sm ${
                      message.type === 'user'
                        ? 'text-black'
                        : message.type === 'error'
                        ? 'bg-red-900/20 text-red-300 border border-red-900/30'
                        : 'bg-[#1D2027] backdrop-blur-sm text-gray-200 border border-[#1D2027]'
                    }`}
                    style={message.type === 'user' ? { background: 'linear-gradient(180deg, #7EDD7E 0%, #57C957 100%)' } : undefined}
                  >
                    {message.type === 'ai' ? (
                      <div className="space-y-4">
                        {/* Header with AI label and action icons (only for content messages) */}
                        <div className="flex items-center justify-between mb-3">
                          <div className="flex items-center space-x-2">
                            <div className="w-6 h-6 bg-[#121318] rounded-full flex items-center justify-center border-2 border-[#79DB79] shadow-sm">
                              <img src="/Astra.png" alt="Astra" className="w-4 h-4" />
                            </div>
                            <span className="text-sm font-medium text-gray-300">
                              Astra
                            </span>
                          </div>
                          
                          {/* Action Icons */}
                          <div className="flex items-center space-x-2">
                            {/* Edit Content Icon (shown first when content) */}
                            {message.messageType === 'content' && (
                              <button
                                onClick={() => handleOpenEditModal(message.content)}
                                className="w-8 h-8 bg-[#121318] rounded-full flex items-center justify-center text-[#79DB79] hover:bg-[#1D2027] transition-colors shadow-sm border border-[#175817]"
                                title="Edit Content"
                              >
                                <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" />
                                </svg>
                              </button>
                            )}
                            {/* Copy message content */}
                            <button
                              onClick={() => handleCopyMessageContent(message)}
                              className={`w-8 h-8 bg-[#121318] rounded-full flex items-center justify-center ${copiedMessageId === message.id ? 'text-[#79DB79]' : 'text-[#79DB79]'} hover:bg-[#1D2027] transition-colors shadow-sm border border-[#175817]`}
                              title={copiedMessageId === message.id ? 'Copied!' : 'Copy content'}
                            >
                              {copiedMessageId === message.id ? (
                                <ClipboardCheck className="w-4 h-4" />
                              ) : (
                                <ClipboardCopy className="w-4 h-4" />
                              )}
                            </button>
                            {message.messageType === 'content' && (
                            <>
                            {/* Regenerate AI Image Icon */}
                            <button
                              onClick={() => handleRegenerateImage(message.content.id)}
                              disabled={regeneratingContentId === message.content.id}
                              className={`w-8 h-8 rounded-full flex items-center justify-center transition-colors shadow-sm border ${regeneratingContentId === message.content.id ? 'bg-[#121318] text-gray-500 border-[#175817] cursor-not-allowed' : 'bg-[#121318] text-[#79DB79] hover:bg-[#1D2027] border-[#175817]'}`}
                              title="Regenerate AI Image"
                            >
                              {regeneratingContentId === message.content.id ? (
                                <div className="animate-spin rounded-full w-4 h-4 border-2 border-current border-t-transparent"></div>
                              ) : (
                                <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
                                </svg>
                              )}
                            </button>
                            
                            {/* Upload Custom Image Icon */}
                            <button
                              onClick={() => {
                                setCurrentContent(message.content);
                                fileInputRef.current?.click();
                              }}
                              className="w-8 h-8 bg-[#121318] rounded-full flex items-center justify-center text-[#79DB79] hover:bg-[#1D2027] transition-colors shadow-sm border border-[#175817]"
                              title="Upload Custom Image"
                            >
                              <ImagePlus className="w-4 h-4" />
                            </button>
                            </>
                            )}
                          </div>
                        </div>
                        
                        {/* Message Content */}
                        {message.messageType === 'content' ? (
                        <div>
                          {/* LinkedIn-style preview container */}
                          <LinkedInPostPreview post={message.content} />
                          
                        {/* Success Message - Show when content is published or scheduled */}
                        {publishSuccessMap[message.content.id] && publishSuccessMap[message.content.id][selectedPlatform] && (
                          <div className="mt-4 p-4 rounded-xl shadow-lg backdrop-blur-sm border border-[#1D2027]" style={{ background: '#121318' }}>
                                {/* Professional Header */}
                                <div className="text-center">
                                  {/* Professional Icon */}
                                  <div className="w-12 h-12 mx-auto mb-3 rounded-full flex items-center justify-center shadow-md" style={{ background: 'linear-gradient(180deg, #7EDD7E 0%, #57C957 100%)' }}>
                                    {publishSuccessMap[message.content.id][selectedPlatform].isScheduled ? (
                                      <Calendar className="w-6 h-6 text-black" />
                                    ) : (
                                      <CheckCircle className="w-6 h-6 text-black" />
                                    )}
                                  </div>
                                  
                                  <h3 className="text-lg font-bold text-gray-100 mb-2">
                                    {publishSuccessMap[message.content.id][selectedPlatform].isScheduled ? 'Successfully Scheduled' : 'Successfully Published'}
                                    {publishSuccessMap[message.content.id][selectedPlatform].testMode && (
                                      <span className="ml-2 px-2 py-1 text-xs font-medium rounded-full border" style={{ background: 'rgba(245, 158, 11, 0.15)', color: '#F59E0B', borderColor: 'rgba(245, 158, 11, 0.3)' }}>
                                        TEST MODE
                                      </span>
                                    )}
                                  </h3>
                                  
                                  <div className="flex items-center justify-center space-x-2 mb-2">
                                    {/* Platform Logo */}
                                    {selectedPlatform === 'linkedin' ? (
                                      <div className="w-5 h-5 bg-blue-700 rounded flex items-center justify-center">
                                        <svg className="w-3 h-3 text-white" viewBox="0 0 24 24" fill="currentColor">
                                          <path d="M20.447 20.452h-3.554v-5.569c0-1.328-.027-3.037-1.852-3.037-1.853 0-2.136 1.445-2.136 2.939v5.667H9.351V9h3.414v1.561h.046c.477-.9 1.637-1.85 3.37-1.85 3.601 0 4.267 2.37 4.267 5.455v6.286zM5.337 7.433c-1.144 0-2.063-.926-2.063-2.065 0-1.138.92-2.063 2.063-2.063 1.14 0 2.064.925 2.064 2.063 0 1.139-.925 2.065-2.064 2.065zm1.782 13.019H3.555V9h3.564v11.452zM22.225 0H1.771C.792 0 0 .774 0 1.729v20.542C0 23.227.792 24 1.771 24h20.451C23.2 24 24 23.227 24 22.271V1.729C24 .774 23.2 0 22.222 0h.003z"/>
                                        </svg>
                                      </div>
                                    ) : selectedPlatform === 'twitter' ? (
                                      <div className="w-5 h-5 bg-gray-900 rounded flex items-center justify-center">
                                        <svg className="w-3 h-3 text-white" viewBox="0 0 24 24" fill="currentColor">
                                          <path d="M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-5.214-6.817L4.99 21.75H1.68l7.73-8.835L1.254 2.25H8.08l4.713 6.231zm-1.161 17.52h1.833L7.084 4.126H5.117z"/>
                                        </svg>
                                      </div>
                                    ) : selectedPlatform === 'facebook' ? (
                                      <div className="w-5 h-5 bg-blue-600 rounded flex items-center justify-center">
                                        <svg className="w-3 h-3 text-white" viewBox="0 0 24 24" fill="currentColor">
                                          <path d="M24 12.073c0-6.627-5.373-12-12-12s-12 5.373-12 12c0 5.99 4.388 10.954 10.125 11.854v-8.385H7.078v-3.47h3.047V9.43c0-3.007 1.792-4.669 4.533-4.669 1.312 0 2.686.235 2.686.235v2.953H15.83c-1.491 0-1.956.925-1.956 1.874v2.25h3.328l-.532 3.47h-2.796v8.385C19.612 23.027 24 18.062 24 12.073z"/>
                                        </svg>
                                      </div>
                                    ) : (
                                      <div className="w-5 h-5 bg-gray-600 rounded flex items-center justify-center">
                                        <span className="text-white text-xs font-bold">{selectedPlatform.charAt(0).toUpperCase()}</span>
                                      </div>
                                    )}
                                    <span className="text-gray-300 font-medium text-sm">
                                      {selectedPlatform === 'linkedin' ? 'LinkedIn' : 
                                       selectedPlatform === 'twitter' ? 'X (Twitter)' : 
                                       selectedPlatform.charAt(0).toUpperCase() + selectedPlatform.slice(1)}
                                    </span>
                                    {!publishSuccessMap[message.content.id][selectedPlatform].isScheduled && (
                                      <Zap className="w-3 h-3 text-[#79DB79]" />
                                    )}
                                  </div>
                                  
                                  <p className="text-gray-300 text-xs mb-3">
                                    {publishSuccessMap[message.content.id][selectedPlatform].isScheduled 
                                      ? 'Post scheduled and will be automatically published' 
                                      : `Your content is now live on ${selectedPlatform === 'linkedin' ? 'LinkedIn' : selectedPlatform === 'twitter' ? 'X (Twitter)' : selectedPlatform.charAt(0).toUpperCase() + selectedPlatform.slice(1)}`
                                    }
                                    {publishSuccessMap[message.content.id][selectedPlatform].testMode && (
                                      <span className="block mt-1 text-yellow-700 font-medium">
                                        (Test mode - {selectedPlatform === 'linkedin' ? 'LinkedIn' : selectedPlatform === 'twitter' ? 'X' : selectedPlatform} service was tested with simulated data)
                                      </span>
                                    )}
                                  </p>
                                  
                                  {/* Test Mode Error Details */}
                                  {publishSuccessMap[message.content.id][selectedPlatform].testMode && (
                                    publishSuccessMap[message.content.id][selectedPlatform].linkedinError || 
                                    publishSuccessMap[message.content.id][selectedPlatform].schedulerError
                                  ) && (
                                    <div className="mt-3 p-3 rounded-lg border" style={{ background: '#121318', borderColor: '#1D2027' }}>
                                      <div className="flex items-center space-x-2 mb-2">
                                        <svg className="w-4 h-4 text-yellow-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
                                        </svg>
                                        <span className="text-xs font-semibold text-yellow-400">Test Details</span>
                                      </div>
                                      <p className="text-xs text-yellow-300">
                                        {publishSuccessMap[message.content.id][selectedPlatform].linkedinError || 
                                         publishSuccessMap[message.content.id][selectedPlatform].schedulerError}
                                      </p>
                                    </div>
                                  )}
                                  
                                  {publishSuccessMap[message.content.id][selectedPlatform].isScheduled && publishSuccessMap[message.content.id][selectedPlatform].scheduledTime && (
                                    <div className="p-2 bg-[#1D2027] rounded-lg border border-[#1D2027] mb-3">
                                      <div className="flex items-center justify-center space-x-2 text-gray-200">
                                        <Clock className="w-3 h-3" />
                                        <span className="text-xs font-medium">
                                          {new Date(publishSuccessMap[message.content.id][selectedPlatform].scheduledTime).toLocaleString('en-IN', {
                                            timeZone: 'Asia/Kolkata',
                                            dateStyle: 'medium',
                                            timeStyle: 'short'
                                          })} IST
                                        </span>
                                      </div>
                                    </div>
                                  )}
                                </div>
                                
                                
                                {publishSuccessMap[message.content.id][selectedPlatform].postUrl && (
                                  <>
                                    {/* Divider */}
                                    <div className="w-full h-px bg-gradient-to-r from-transparent via-[#79DB79]/40 to-transparent my-3"></div>
                                    
                                    {/* URL Display Section */}
                                    <div className="bg-[#121318]/80 backdrop-blur-sm rounded-lg p-3 border border-[#1D2027] mb-3">
                                      <div className="flex items-center space-x-2 mb-2">
                                        <ExternalLink className="w-4 h-4 text-[#79DB79]" />
                                        <span className="text-xs font-semibold text-gray-200">Post URL</span>
                                      </div>
                                      
                                      {/* URL Container */}
                                      <div className="flex items-center space-x-2 bg-[#121318] rounded-lg p-2 border border-[#1D2027]">
                                        <div className="flex-1 min-w-0">
                                          <p className="text-xs text-gray-300 truncate font-mono bg-[#1D2027] px-2 py-1 rounded">
                                            {publishSuccessMap[message.content.id][selectedPlatform].postUrl}
                                          </p>
                                        </div>
                                        <button
                                          onClick={() => handleCopyUrl(publishSuccessMap[message.content.id][selectedPlatform].postUrl)}
                                          className={`flex items-center space-x-1 px-2 py-1 rounded-lg font-medium text-xs transition-all duration-200 ${
                                            copiedUrl 
                                              ? 'bg-[#175817] text-white border border-[#175817]' 
                                              : 'bg-[#1D2027] hover:bg-[#121318] text-gray-300 border border-[#1D2027] hover:border-[#1D2027]'
                                          }`}
                                          title={copiedUrl ? 'Copied!' : 'Copy URL'}
                                        >
                                          {copiedUrl ? (
                                            <>
                                              <Check className="w-3 h-3" />
                                              <span>Copied!</span>
                                            </>
                                          ) : (
                                            <>
                                              <Copy className="w-3 h-3" />
                                              <span>Copy</span>
                                            </>
                                          )}
                                        </button>
                                      </div>
                                    </div>
                                    
                                    {/* Action Buttons */}
                                    <div className="flex justify-center space-x-2">
                                      <button
                                        onClick={() => window.open(publishSuccessMap[message.content.id][selectedPlatform].postUrl, '_blank')}
                                        className="flex items-center space-x-2 px-4 py-2 text-black rounded-lg transition-all duration-200 shadow-md hover:shadow-lg transform hover:scale-105 font-medium text-sm border"
                                        style={{ background: 'linear-gradient(180deg, #7EDD7E 0%, #57C957 100%)', borderColor: '#175817' }}
                                      >
                                        <ExternalLink className="w-3 h-3" />
                                        <span>View Post</span>
                                      </button>
                                      
                                      <button
                                        onClick={() => handleCopyUrl(publishSuccessMap[message.content.id][selectedPlatform].postUrl)}
                                        className={`flex items-center space-x-2 px-4 py-2 rounded-lg font-medium transition-all duration-200 shadow-md hover:shadow-lg transform hover:scale-105 text-sm ${
                                          copiedUrl
                                            ? 'bg-[#175817] text-white border border-[#175817]'
                                            : 'bg-[#121318] text-gray-300 border border-[#1D2027] hover:border-[#1D2027]'
                                        }`}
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
                                {publishSuccessMap[message.content.id][selectedPlatform].isScheduled && (
                                  <div className="mt-3 flex justify-center gap-2">
                                    <button
                                      onClick={() => openScheduleModal(message.content)}
                                      className="px-3 py-1.5 rounded-lg text-xs font-medium bg-[#1D2027] text-gray-300 border border-[#1D2027] hover:bg-[#121318]"
                                    >
                                      Change Time
                                    </button>
                                    <button
                                      onClick={() => handleUnschedule(message.content.id)}
                                      className="px-3 py-1.5 rounded-lg text-xs font-medium bg-red-900/20 text-red-300 border border-red-900/30 hover:bg-red-900/30"
                                    >
                                      Unschedule
                                    </button>
                                  </div>
                                )}
                              </div>
                            )}
                            
                            {/* Modern Action Buttons - Only show when not editing and not published to current platform */}
                            {!editingContent && (!publishSuccessMap[message.content.id] || !publishSuccessMap[message.content.id][selectedPlatform]) && (
                              <div className="mt-4 flex flex-col items-center">
                                {/* Prominent counter/warning ABOVE buttons for X (Twitter) */}
                                {selectedPlatform === 'twitter' && (
                                  <div className="mb-2 flex items-center justify-center space-x-2" aria-live="polite">
                                    {isTwitterOverLimitFor(message?.content?.content_text) && (
                                      <>
                                        <span
                                          className={`inline-block px-2 py-1 text-xs font-medium rounded-md border`}
                                          style={{ color: '#F87171', borderColor: 'rgba(248,113,113,0.3)', background: 'rgba(239,68,68,0.08)' }}
                                        >
                                          {`Character limit exceed ${getTwitterCharCountFor(message?.content?.content_text)}/280`}
                                        </span>
                                        <button
                                          onClick={() => handleOpenEditModal(message.content)}
                                          className="w-8 h-8 bg-[#121318] rounded-full flex items-center justify-center text-[#79DB79] hover:bg-[#1D2027] transition-colors shadow-sm border border-[#175817]"
                                          title="Edit Content"
                                          aria-label="Edit Content"
                                        >
                                          <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" />
                                          </svg>
                                        </button>
                                      </>
                                    )}
                                  </div>
                                )}
                                {/* OPTION 1: Compact Split Button (CURRENT) */}
                                <div className="flex bg-[#121318] rounded-lg border border-[#1D2027] shadow-sm overflow-hidden">
                                  <button
                                    onClick={() => {
                                      setCurrentContent(message.content);
                                      handlePublish();
                                    }}
                                    disabled={publishing || isTwitterOverLimitFor(message?.content?.content_text)}
                                    className={`px-4 py-2.5 flex items-center space-x-2 text-sm font-medium transition-all duration-200 ${
                                      publishing || isTwitterOverLimitFor(message?.content?.content_text)
                                        ? 'bg-[#1D2027] text-gray-500 cursor-not-allowed'
                                        : 'text-black'
                                    } border-r border-[#1D2027]`}
                                    style={publishing || isTwitterOverLimitFor(message?.content?.content_text) ? undefined : { background: 'linear-gradient(180deg, #7EDD7E 0%, #57C957 100%)' }}
                                  >
                                    {publishing ? (
                                      <>
                                        <LoadingSpinner size="w-3 h-3" />
                                        <span>Publishing...</span>
                                      </>
                                    ) : (
                                      <>
                                        <Zap className="w-3 h-3" />
                                        <span>Publish Now</span>
                                      </>
                                    )}
                                  </button>
                                  {(selectedPlatform === 'linkedin' || selectedPlatform === 'twitter') && (
                                    <button
                                      onClick={() => openScheduleModal(message.content)}
                                      disabled={publishing || isTwitterOverLimitFor(message?.content?.content_text)}
                                      className="px-4 py-2.5 flex items-center space-x-2 text-sm font-medium bg-[#121318] text-gray-300 hover:bg-[#1D2027] transition-all duration-200 disabled:opacity-50"
                                    >
                                      <Calendar className="w-3 h-3" />
                                      <span>Schedule</span>
                                    </button>
                                  )}
                                </div>

                                {/* OPTION 2: Floating Action Buttons 
                                <div className="flex space-x-2">
                                  <button
                                    onClick={() => {
                                      setCurrentContent(message.content);
                                      handlePublish();
                                    }}
                                    disabled={publishing}
                                    className={`w-10 h-10 rounded-full flex items-center justify-center transition-all duration-200 shadow-lg ${
                                      publishing
                                        ? 'bg-green-300 cursor-not-allowed'
                                        : 'bg-green-500 text-white hover:bg-green-600 hover:shadow-xl hover:scale-110'
                                    }`}
                                    title="Publish Now"
                                  >
                                    {publishing ? (
                                      <LoadingSpinner size="w-4 h-4" />
                                    ) : (
                                      <Zap className="w-4 h-4" />
                                    )}
                                  </button>
                                  {selectedPlatform === 'linkedin' && (
                                    <button
                                      onClick={() => openScheduleModal(message.content)}
                                      disabled={publishing}
                                      className="w-10 h-10 rounded-full flex items-center justify-center bg-blue-500 text-white hover:bg-blue-600 transition-all duration-200 shadow-lg hover:shadow-xl hover:scale-110 disabled:opacity-50"
                                      title="Schedule Post"
                                    >
                                      <Calendar className="w-4 h-4" />
                                    </button>
                                  )}
                                </div>
                                */}

                                {/* OPTION 3: Pill Buttons with Badge
                                <div className="flex space-x-2">
                                  <button
                                    onClick={() => {
                                      setCurrentContent(message.content);
                                      handlePublish();
                                    }}
                                    disabled={publishing}
                                    className={`relative px-3 py-1.5 rounded-full text-xs font-medium transition-all duration-200 flex items-center space-x-1.5 ${
                                      publishing
                                        ? 'bg-green-100 text-green-400 cursor-not-allowed'
                                        : 'bg-green-500 text-white hover:bg-green-600 shadow-sm hover:shadow-md'
                                    }`}
                                  >
                                    {publishing ? (
                                      <>
                                        <LoadingSpinner size="w-3 h-3" />
                                        <span>Publishing...</span>
                                      </>
                                    ) : (
                                      <>
                                        <Zap className="w-3 h-3" />
                                        <span>Publish</span>
                                        <span className="bg-green-400 text-green-900 px-1.5 py-0.5 rounded text-xs font-bold">NOW</span>
                                      </>
                                    )}
                                  </button>
                                  {selectedPlatform === 'linkedin' && (
                                    <button
                                      onClick={() => openScheduleModal(message.content)}
                                      disabled={publishing}
                                      className="px-3 py-1.5 rounded-full text-xs font-medium bg-blue-500 text-white hover:bg-blue-600 transition-all duration-200 flex items-center space-x-1.5 shadow-sm hover:shadow-md disabled:opacity-50"
                                    >
                                      <Calendar className="w-3 h-3" />
                                      <span>Schedule</span>
                                    </button>
                                  )}
                                </div>
                                */}

                                {/* OPTION 4: Modern Glass Cards
                                <div className="flex space-x-2">
                                  <button
                                    onClick={() => {
                                      setCurrentContent(message.content);
                                      handlePublish();
                                    }}
                                    disabled={publishing}
                                    className={`px-3 py-2 backdrop-blur-sm bg-white/80 border border-white/20 rounded-lg text-xs font-medium transition-all duration-300 flex items-center space-x-1.5 shadow-lg ${
                                      publishing
                                        ? 'text-green-400 cursor-not-allowed'
                                        : 'text-green-600 hover:bg-green-50/80 hover:shadow-xl hover:scale-105'
                                    }`}
                                  >
                                    {publishing ? (
                                      <>
                                        <LoadingSpinner size="w-3 h-3" />
                                        <span>Publishing...</span>
                                      </>
                                    ) : (
                                      <>
                                        <div className="w-2 h-2 bg-green-500 rounded-full animate-pulse"></div>
                                        <Zap className="w-3 h-3" />
                                        <span>Publish Now</span>
                                      </>
                                    )}
                                  </button>
                                  {selectedPlatform === 'linkedin' && (
                                    <button
                                      onClick={() => openScheduleModal(message.content)}
                                      disabled={publishing}
                                      className="px-3 py-2 backdrop-blur-sm bg-white/80 border border-white/20 rounded-lg text-xs font-medium text-blue-600 hover:bg-blue-50/80 transition-all duration-300 flex items-center space-x-1.5 shadow-lg hover:shadow-xl hover:scale-105 disabled:opacity-50"
                                    >
                                      <Calendar className="w-3 h-3" />
                                      <span>Schedule</span>
                                    </button>
                                  )}
                                </div>
                                */}

                                {/* OPTION 5: Segmented Control Style
                                <div className="p-1 bg-gray-100 rounded-lg flex">
                                  <button
                                    onClick={() => {
                                      setCurrentContent(message.content);
                                      handlePublish();
                                    }}
                                    disabled={publishing}
                                    className={`px-3 py-1.5 rounded-md text-xs font-medium transition-all duration-200 flex items-center space-x-1.5 ${
                                      publishing
                                        ? 'bg-green-200 text-green-500 cursor-not-allowed'
                                        : 'bg-green-500 text-white shadow-sm'
                                    }`}
                                  >
                                    {publishing ? (
                                      <>
                                        <LoadingSpinner size="w-3 h-3" />
                                        <span>Publishing</span>
                                      </>
                                    ) : (
                                      <>
                                        <Zap className="w-3 h-3" />
                                        <span>Publish</span>
                                      </>
                                    )}
                                  </button>
                                  {selectedPlatform === 'linkedin' && (
                                    <button
                                      onClick={() => openScheduleModal(message.content)}
                                      disabled={publishing}
                                      className="px-3 py-1.5 rounded-md text-xs font-medium bg-white text-gray-700 hover:bg-gray-50 transition-all duration-200 flex items-center space-x-1.5 disabled:opacity-50 shadow-sm"
                                    >
                                      <Calendar className="w-3 h-3" />
                                      <span>Schedule</span>
                                    </button>
                                  )}
                                </div>
                                */}

                              </div>
                            )}
                          </div>
                        ) : (
                          /* Chat message */
                          <div className="leading-relaxed text-gray-200">
                            {typeof message.content === 'string' ? (
                              <MarkdownRenderer content={message.content} />
                            ) : (
                              'Error displaying message'
                            )}
                          </div>
                        )}
                        
                        {/* AI Suggestions - show for both content and chat messages */}
                        {message.suggestions && message.suggestions.length > 0 && (
                          <div className={`mt-4 pt-3 border-t ${isTwitterOverLimitFor(message?.content?.content_text) ? 'border-red-900/60' : 'border-[#1D2027]'}`}>
                            <p className="text-xs text-gray-400 mb-2">Suggestions:</p>
                            <div className="flex flex-wrap gap-2">
                              {message.suggestions.map((suggestion, index) => (
                                <button
                                  key={index}
                                  onClick={() => setInput(suggestion)}
                                  className={`px-3 py-1 text-xs rounded-full transition-colors border ${isTwitterOverLimitFor(message?.content?.content_text) ? 'bg-red-900/20 text-red-300 border-red-900/40' : 'bg-[#175817]/30 text-[#79DB79] border-[#175817]/50 hover:bg-[#175817]/50'}`}
                                >
                                  {suggestion}
                                </button>
                              ))}
                            </div>
                          </div>
                        )}
                      </div>
                    ) : (
                      <div className="space-y-3">
                        {/* User message text */}
                        <p className="leading-relaxed">{message.content}</p>
                        
                        {/* User message image if present */}
                        {message.hasImage && message.imageUrl && (
                          <div className="mt-3">
                            <img
                              src={message.imageUrl}
                              alt="User uploaded image"
                              className="w-full max-w-md rounded-lg border border-[#1D2027]/30 shadow-sm"
                              onError={() => handleUserImageError(message)}
                            />
                          </div>
                        )}
                        
                        {/* User message timestamp */}
                        {message.timestamp && (
                          <div className="text-xs text-gray-700 mt-2 text-right font-medium">
                            {new Date(message.timestamp).toLocaleString('en-IN', {
                              timeZone: 'Asia/Kolkata',
                              dateStyle: 'short',
                              timeStyle: 'short'
                            })} IST
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                </div>
              ))}
              
              {loading && (
                <div className="flex justify-start">
                  <div className="bg-[#121318]/90 backdrop-blur-sm border border-[#1D2027] px-6 py-4 rounded-2xl shadow-sm min-w-[300px] max-w-[500px]">
                    <div className="flex items-center space-x-3">
                      {/* Dynamic AI Avatar with Pulse Animation */}
                      <div className="relative">
                        <div className="w-6 h-6 bg-[#121318] rounded-full flex items-center justify-center border-2 border-[#79DB79] shadow-sm">
                          <img src="/Astra.png" alt="Astra" className="w-4 h-4" />
                        </div>
                        {/* Pulsing Ring Animation */}
                        <div className="absolute inset-0 rounded-full border-2 border-[#79DB79] animate-ping opacity-20"></div>
                        <div className="absolute inset-0 rounded-full border-2 border-[#79DB79] animate-ping opacity-10" style={{ animationDelay: '0.5s' }}></div>
                      </div>
                      
                      {/* Dynamic Loading Text with Typing Animation */}
                      <div className="flex items-center space-x-2">
                        <span className="text-sm font-medium text-gray-300">Astra</span>
                        <div className="flex space-x-1">
                          <div className="w-1 h-1 bg-[#79DB79] rounded-full animate-bounce" style={{ animationDelay: '0ms' }}></div>
                          <div className="w-1 h-1 bg-[#79DB79] rounded-full animate-bounce" style={{ animationDelay: '150ms' }}></div>
                          <div className="w-1 h-1 bg-[#79DB79] rounded-full animate-bounce" style={{ animationDelay: '300ms' }}></div>
                        </div>
                      </div>
                    </div>
                    
                    {/* Dynamic Status Messages with Rotation */}
                    <div className="mt-3 text-xs text-gray-400 italic">
                      <div className="relative h-5 overflow-hidden">
                        <div className="absolute inset-0 animate-pulse">
                          <RotatingMessages />
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              )}
              
              <div ref={messagesEndRef} />
            </div>
          )}
        </div>

      {/* Input Area - Sticky at bottom */}
      <div className="sticky bottom-0 px-3 py-3 z-10" style={{ paddingBottom: 'calc(env(safe-area-inset-bottom, 0px) + 12px)' }}>
        {/* Centered Input Bar */}
        <div className="max-w-full md:max-w-3xl mx-auto">
          {/* Image Preview - Show above input when image is uploaded */}
          {uploadedImage && (
            <div className="mb-3 bg-[#121318]/95 backdrop-blur-md border border-[#1D2027] rounded-2xl p-4 shadow-sm">
              <div className="flex items-center justify-between mb-3">
                <div className="flex items-center space-x-2">
                  <Image className="w-5 h-5 text-[#79DB79]" />
                  <span className="text-sm font-medium text-gray-300">Image ready for analysis</span>
                </div>
                <button
                  onClick={removeUploadedImage}
                  className="w-6 h-6 text-gray-400 hover:text-red-500 transition-colors"
                  title="Remove image"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>
              <div className="flex items-center space-x-3">
                <img
                  src={imagePreview}
                  alt="Uploaded for analysis"
                  className="w-16 h-16 object-cover rounded-lg border border-[#1D2027]"
                />
                <div className="flex-1">
                  <p className="text-sm text-gray-300 mb-1">
                    <strong>{uploadedImage.name}</strong> • {uploadedImage.size > 1024 * 1024 ? `${(uploadedImage.size / (1024 * 1024)).toFixed(1)} MB` : `${Math.round(uploadedImage.size / 1024)} KB`}
                  </p>
                  <p className="text-xs text-[#79DB79] font-medium">
                    Type your prompt below to analyze this image
                  </p>
                </div>
              </div>
            </div>
          )}

                     {/* Input Field */}
           <div className="flex items-end space-x-2 md:space-x-3 bg-[#121318]/95 backdrop-blur-md border border-[#1D2027] rounded-2xl px-3 md:px-4 py-2.5 md:py-3 shadow-sm mb-3">
            {/* Plus Icon for Image Upload */}
            <button
              onClick={() => imageAnalysisFileInputRef.current?.click()}
              className="w-8 h-8 bg-[#121318] rounded-full flex items-center justify-center text-[#79DB79] hover:bg-[#1D2027] transition-colors shadow-sm border border-[#175817]"
              title="Upload image for AI analysis"
            >
              <ImagePlus className="w-4 h-4" />
            </button>

            <textarea
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                  e.preventDefault();
                  handleSendMessage();
                }
              }}
              placeholder={uploadedImage ? "Ask about this image..." : "Ask Astra..."}
              className="flex-1 bg-transparent border-none outline-none text-gray-200 placeholder-gray-500 text-base md:text-lg resize-none overflow-y-auto"
              style={{ 
                minHeight: '24px',
                maxHeight: '120px',
                height: 'auto'
              }}
              onInput={(e) => {
                e.target.style.height = 'auto';
                const newHeight = Math.min(e.target.scrollHeight, 120);
                e.target.style.height = newHeight + 'px';
                if (e.target.scrollHeight > 120) {
                  e.target.style.overflowY = 'auto';
                } else {
                  e.target.style.overflowY = 'hidden';
                }
              }}
              disabled={loading}
              rows={1}
            />
            
            {/* Send Button */}
            <button
              onClick={handleSendMessage}
              disabled={loading || !input.trim()}
              className="w-8 h-8 rounded-full flex items-center justify-center text-black transition-colors shadow-sm disabled:opacity-50 disabled:cursor-not-allowed"
              style={{ background: 'linear-gradient(180deg, #7EDD7E 0%, #57C957 100%)' }}
            >
              {loading && analyzingImage ? (
                <LoadingSpinner size="w-4 h-4" />
              ) : (
              <Send className="w-4 h-4" />
              )}
            </button>
          </div>

          {/* Configuration Options */}
          <div className="flex flex-wrap items-center justify-center gap-2 sm:gap-3 bg-[#121318]/60 backdrop-blur-sm border border-[#1D2027] rounded-2xl px-3 md:px-4 py-2.5 md:py-3 shadow-sm mb-3">
            {/* Platform Selection */}
            <div className="flex items-center space-x-1.5">
              <Target className="w-4 h-4 text-[#79DB79]" />
              <span className="text-xs font-medium text-gray-300">Platform:</span>
              <div className="flex flex-wrap gap-1">
                {platforms.map((platform) => {
                  const IconComponent = PlatformIcons[platform.value];
                  return (
                  <button
                    key={platform.value}
                    onClick={() => setSelectedPlatform(platform.value)}
                      className={`relative flex items-center space-x-1.5 px-2 py-1.5 rounded-lg text-xs font-medium transition-all duration-200 border ${
                      selectedPlatform === platform.value
                        ? `${platform.color} text-white shadow-sm ring-2 ring-[#79DB79] border-[#175817]`
                        : 'bg-[#121318] text-gray-300 hover:bg-[#1D2027] border-[#1D2027]'
                    }`}
                    title={platform.directPublish ? `${platform.label} - Direct publishing available` : `${platform.label} - Manual publishing`}
                  >
                      <IconComponent />
                    <span className="hidden sm:inline">{platform.label}</span>
                    {platform.directPublish && (
                      <span className="text-xs">⚡</span>
                    )}
                  </button>
                  );
                })}
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Modern Schedule Modal */}
      {showScheduleModal && (
        <div className="fixed inset-0 bg-black/60 backdrop-blur-md flex items-center justify-center z-50 p-4">
          <div className="rounded-2xl shadow-2xl border w-full max-w-3xl max-h-[90vh] overflow-y-auto" style={{ background: '#121318', borderColor: '#1D2027' }}>
            {/* Header with Green Gradient */}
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
              
              {/* Platform Badge */}
              <div className="mt-3 flex items-center space-x-2">
                <div className="flex items-center space-x-2 px-2 py-1 rounded-full border" style={{ background: 'rgba(0,0,0,0.1)', borderColor: 'rgba(255,255,255,0.3)' }}>
                  {selectedPlatform === 'linkedin' ? (
                    <>
                  <div className="w-4 h-4 bg-blue-700 rounded flex items-center justify-center">
                    <svg className="w-2.5 h-2.5 text-white" viewBox="0 0 24 24" fill="currentColor">
                      <path d="M20.447 20.452h-3.554v-5.569c0-1.328-.027-3.037-1.852-3.037-1.853 0-2.136 1.445-2.136 2.939v5.667H9.351V9h3.414v1.561h.046c.477-.9 1.637-1.85 3.37-1.85 3.601 0 4.267 2.37 4.267 5.455v6.286zM5.337 7.433c-1.144 0-2.063-.926-2.063-2.065 0-1.138.92-2.063 2.063-2.063 1.14 0 2.064.925 2.064 2.063 0 1.139-.925 2.065-2.064 2.065zm1.782 13.019H3.555V9h3.564v11.452zM22.225 0H1.771C.792 0 0 .774 0 1.729v20.542C0 23.227.792 24 1.771 24h20.451C23.2 24 24 23.227 24 22.271V1.729C24 .774 23.2 0 22.222 0h.003z"/>
                    </svg>
                  </div>
                  <span className="text-white text-xs font-medium">LinkedIn</span>
                    </>
                  ) : selectedPlatform === 'twitter' ? (
                    <>
                      <div className="w-4 h-4 bg-gray-900 rounded flex items-center justify-center">
                        <svg className="w-2.5 h-2.5 text-white" viewBox="0 0 24 24" fill="currentColor">
                          <path d="M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-5.214-6.817L4.99 21.75H1.68l7.73-8.835L1.254 2.25H8.08l4.713 6.231zm-1.161 17.52h1.833L7.084 4.126H5.117z"/>
                        </svg>
                </div>
                      <span className="text-white text-xs font-medium">X (Twitter)</span>
                    </>
                  ) : selectedPlatform === 'facebook' ? (
                    <>
                      <div className="w-4 h-4 bg-blue-600 rounded flex items-center justify-center">
                        <svg className="w-2.5 h-2.5 text-white" viewBox="0 0 24 24" fill="currentColor">
                          <path d="M24 12.073c0-6.627-5.373-12-12-12s-12 5.373-12 12c0 5.99 4.388 10.954 10.125 11.854v-8.385H7.078v-3.47h3.047V9.43c0-3.007 1.792-4.669 4.533-4.669 1.312 0 2.686.235 2.686.235v2.953H15.83c-1.491 0-1.956.925-1.956 1.874v2.25h3.328l-.532 3.47h-2.796v8.385C19.612 23.027 24 18.062 24 12.073z"/>
                        </svg>
                      </div>
                      <span className="text-white text-xs font-medium">Facebook</span>
                    </>
                  ) : (
                    <>
                      <div className="w-4 h-4 bg-gray-600 rounded flex items-center justify-center">
                        <span className="text-white text-xs font-bold">{selectedPlatform.charAt(0).toUpperCase()}</span>
                      </div>
                      <span className="text-white text-xs font-medium">{selectedPlatform.charAt(0).toUpperCase() + selectedPlatform.slice(1)}</span>
                    </>
                  )}
                </div>
              </div>
            </div>

            {/* Modal Body */}
            <div className="p-5 space-y-5" style={{ background: '#121318' }}>
              
              {/* Suggested Times - Compact */}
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

              {/* Custom Date/Time - two-column layout to avoid scrolling */}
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
                        id="scheduleDateInput"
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
                          const el = document.getElementById('scheduleDateInput');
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
                        id="scheduleTimeInput"
                        type="time"
                        value={scheduleTime}
                        onChange={(e) => setScheduleTime(e.target.value)}
                        className="w-full pr-9 px-3 py-2 rounded-lg focus:outline-none transition-all duration-200 text-sm"
                        style={{ background: '#121318', border: '1px solid #1D2027', color: '#E5E7EB' }}
                      />
                      <button
                        type="button"
                        onClick={() => {
                          const el = document.getElementById('scheduleTimeInput');
                          if (el && typeof el.showPicker === 'function') { el.showPicker(); } else { el?.focus(); }
                        }}
                        className="absolute inset-y-0 right-2 flex items-center"
                        aria-label="Open time picker"
                      >
                        <Clock className="w-4 h-4" style={{ color: '#79DB79' }} />
                      </button>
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
                  disabled={scheduling || !scheduleDate || !scheduleTime}
                  className={`px-5 py-2 rounded-lg font-medium transition-all duration-200 flex items-center space-x-2 text-sm ${
                    scheduling || !scheduleDate || !scheduleTime
                      ? 'bg-[#1D2027] cursor-not-allowed text-gray-500 border border-[#1D2027]'
                      : 'text-black shadow-md hover:shadow-lg border border-[#175817]'
                  }`}
                  style={scheduling || !scheduleDate || !scheduleTime ? undefined : { background: 'linear-gradient(180deg, #7EDD7E 0%, #57C957 100%)' }}
                >
                  {scheduling ? (
                    <>
                      <LoadingSpinner size="w-3 h-3" />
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

      {/* Edit Content Modal */}
      <EditContentModal
        isOpen={showEditModal}
        onClose={handleCloseEditModal}
        content={modalEditingContent}
        onContentUpdate={handleContentUpdate}
        publishSuccessMap={publishSuccessMap}
        setPublishSuccessMap={setPublishSuccessMap}
      />

    </div>
  );
};

export default ChatInterface;
