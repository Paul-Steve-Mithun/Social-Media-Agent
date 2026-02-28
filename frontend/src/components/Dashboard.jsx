import React, { useState, useEffect, useRef } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import { LogOut, MessageSquare, Hash, Share2, Menu, X, Zap, Palette, BarChart3, Linkedin, Twitter, Instagram, Facebook, Calendar, ChevronDown, User, Newspaper } from 'lucide-react';
import ChatInterface from './ChatInterface';
import ContentHistory from './ContentHistory';
import MyPosts from './MyPosts';
import NewsDisplay from './NewsDisplay';
import axios from 'axios';
import Swal from 'sweetalert2';

const Dashboard = () => {
  const { user, logout } = useAuth();
  const [activeTab, setActiveTab] = useState('chat');
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [socialConnections, setSocialConnections] = useState([]);
  const [profileMenuOpen, setProfileMenuOpen] = useState(false);
  const profileMenuRef = useRef(null);
  const logo = '/Simbli.png';
  const navigate = useNavigate();
  const location = useLocation();


  const handleLogout = () => {
    try { logout(); } catch (e) {}
    try { localStorage.removeItem('access-token'); } catch (_) {}
    try { localStorage.removeItem('mail'); } catch (_) {}
    navigate('/login');
  };

 
  // Fetch social connections on component mount and handle tab query
  useEffect(() => {
    fetchSocialConnections();
    checkUrlParams();
    const params = new URLSearchParams(window.location.search);
    const tab = params.get('tab');
    if (tab === 'social') {
      setActiveTab('social');
    }
  }, []);

  // React to query param changes while already on Dashboard (e.g., navigating from modals)
  useEffect(() => {
    const params = new URLSearchParams(location.search);
    const tab = params.get('tab');
    if (tab === 'social' && activeTab !== 'social') {
      setActiveTab('social');
    }
  }, [location.search]);

  // Check for LinkedIn and X connection success/error from URL params
  const checkUrlParams = () => {
    const urlParams = new URLSearchParams(window.location.search);
    const linkedinConnected = urlParams.get('linkedin_connected');
    const linkedinError = urlParams.get('linkedin_error');
    const xConnected = urlParams.get('x_connected');
    const xError = urlParams.get('x_error');
    const facebookConnected = urlParams.get('facebook_connected');
    const facebookError = urlParams.get('facebook_error');
    const errorMessage = urlParams.get('error_message');



    if (linkedinConnected === 'true') {
      fetchSocialConnections(); // Refresh connections
      // Clean up URL
      window.history.replaceState({}, document.title, window.location.pathname);
    }

    if (linkedinError === 'true') {
      // Clean up URL
      window.history.replaceState({}, document.title, window.location.pathname);
    }

    if (xConnected === 'true') {
      fetchSocialConnections(); // Refresh connections
      // Clean up URL
      window.history.replaceState({}, document.title, window.location.pathname);
    }

    if (xError === 'true') {
      // Clean up URL
      window.history.replaceState({}, document.title, window.location.pathname);
    }

    if (facebookConnected === 'true') {
      fetchSocialConnections(); // Refresh connections
      window.history.replaceState({}, document.title, window.location.pathname);
    }

    if (facebookError === 'true') {
      window.history.replaceState({}, document.title, window.location.pathname);
    }
  };

  const fetchSocialConnections = async () => {
    try {
      // const response = await axios.get('/auth/social-connections');

    const token = localStorage.getItem('access-token'); // or from context
    const response = await axios.get('/auth/social-connections', {
      headers: {
        Authorization: `Bearer ${token}`,
      },
    });

      const normalizePlatform = (p) => {
        if (!p) return '';
        if (typeof p === 'string') return p.toLowerCase();
        if (typeof p === 'object' && p.value) return String(p.value).toLowerCase();
        return String(p).toLowerCase();
      };
      const normalized = Array.isArray(response.data)
        ? response.data.map((c) => ({
            platform: normalizePlatform(c.platform),
            is_connected: Boolean(c.is_connected ?? c.connected),
            profile_info: c.profile_info || {},
            connected_at: c.connected_at || null,
            id: c.id ?? c._id ?? null,
          }))
        : [];
      setSocialConnections(normalized);
    } catch (error) {
      console.error('Failed to fetch social connections:', error);
    }
  };

  const handleConnect = async (platform) => {
    try {
      const token = localStorage.getItem('access-token');
      const authHeaders = token ? { Authorization: `Bearer ${token}` } : {};
      console.log('[Connect] Platform:', platform, 'Auth header set:', !!token);

      if (platform === 'linkedin') {
        const response = await axios.get('/auth/linkedin/connect', { headers: authHeaders });
        if (response.data.auth_url) {
          window.location.href = response.data.auth_url;
        }
      } else if (platform === 'twitter') {
        const response = await axios.get('/auth/x/connect', { headers: authHeaders });
        if (response.data.auth_url) {
          window.location.href = response.data.auth_url;
        }
      } else if (platform === 'facebook') {
        const response = await axios.get('/auth/facebook/connect', { headers: authHeaders });
        if (response.data.auth_url) {
          window.location.href = response.data.auth_url;
        }
      } else if (platform === 'instagram') {
        // No backend OAuth yet; open Instagram as a placeholder action
        window.open('https://www.instagram.com/', '_blank');
      } else {
        // Handle platform not available
      }
    } catch (error) {
      console.error('[Connect] Error:', error?.response?.status, error?.response?.data || error?.message);
      // Handle connection error silently
    }
  };

  const handleDisconnect = async (platform) => {
    try {
      const token = localStorage.getItem('access-token');
      const authHeaders = token ? { Authorization: `Bearer ${token}` } : {};

      if (platform === 'linkedin') {
        await axios.delete('/auth/linkedin/disconnect', { headers: authHeaders });
        fetchSocialConnections();
      } else if (platform === 'twitter') {
        // Get the connection ID first
        const connection = socialConnections.find(conn => conn.platform === 'twitter');
        console.log('X disconnect - Found connection:', connection);
        if (connection && connection.id) {
          console.log('X disconnect - Attempting to disconnect with ID:', connection.id);
          await axios.delete(`/auth/x/connections/${connection.id}`, { headers: authHeaders });
          console.log('X disconnect - Success, refreshing connections');
          fetchSocialConnections();
        } else {
          console.error('X disconnect - No connection found or no ID:', connection);
        }
      } else if (platform === 'facebook') {
        const connection = socialConnections.find(conn => conn.platform === 'facebook');
        if (connection && connection.id) {
          await axios.delete(`/auth/facebook/connections/${connection.id}`, { headers: authHeaders });
          fetchSocialConnections();
        }
      } else {
        // Handle platform not available
      }
    } catch (error) {
      console.error('[Disconnect] Error:', error?.response?.status, error?.response?.data || error?.message);
      // Handle disconnection error silently
    }
  };



  const navigationItems = [
    { id: 'chat', label: 'AI Chat', icon: MessageSquare, color: 'text-[#79DB79]', bgColor: 'bg-[#1D2027]' },
    { id: 'history', label: 'Content History', icon: Hash, color: 'text-[#79DB79]', bgColor: 'bg-[#1D2027]' },
    { id: 'posts', label: 'My Posts', icon: Calendar, color: 'text-[#79DB79]', bgColor: 'bg-[#1D2027]' },
    { id: 'news', label: 'News & Trends', icon: Newspaper, color: 'text-[#79DB79]', bgColor: 'bg-[#1D2027]' },
    { id: 'social', label: 'Social Media', icon: Share2, color: 'text-[#79DB79]', bgColor: 'bg-[#1D2027]' },
    { id: 'analytics', label: 'Analytics', icon: BarChart3, color: 'text-[#79DB79]', bgColor: 'bg-[#1D2027]' },
    { id: 'templates', label: 'Templates', icon: Palette, color: 'text-[#79DB79]', bgColor: 'bg-[#1D2027]' },
  ];

  const socialPlatforms = [
    { 
      id: 'linkedin', 
      name: 'LinkedIn', 
      icon: Linkedin, 
      color: 'text-blue-600', 
      bgColor: 'bg-blue-50',
      borderColor: 'border-blue-200',
      connected: false 
    },
    { 
      id: 'twitter', 
      name: 'X (Twitter)', 
      icon: Twitter, 
      color: 'text-gray-800', 
      bgColor: 'bg-gray-50',
      borderColor: 'border-gray-200',
      connected: false 
    },
    { 
      id: 'instagram', 
      name: 'Instagram', 
      icon: Instagram, 
      color: 'text-pink-600', 
      bgColor: 'bg-pink-50',
      borderColor: 'border-pink-200',
      connected: false 
    },
    { 
      id: 'facebook', 
      name: 'Facebook', 
      icon: Facebook, 
      color: 'text-blue-700', 
      bgColor: 'bg-blue-50',
      borderColor: 'border-blue-200',
      connected: false 
    }
  ];

  // Update social platforms with connection status and profile info
  const updatedSocialPlatforms = socialPlatforms.map(platform => {
    const connection = socialConnections.find(conn => conn.platform === platform.id);
    return {
      ...platform,
      connected: connection?.is_connected || connection?.connected || false,
      profileInfo: connection?.profile_info || null
    };
  });

  // Compute avatar initial only (profile image fetch removed)
  const userInitial = (user?.name || user?.email || 'U').toString().charAt(0).toUpperCase();

  return (
    <div className="min-h-screen flex" style={{ background: '#121318' }}>
      <style>{`
        .swal2-popup-custom { 
          background: #09090B !important; 
          border: 1px solid #1D2027 !important; 
          border-radius: 14px !important; 
          box-shadow: 0 10px 30px rgba(0,0,0,0.4) !important;
          color: #E5E7EB !important;
          padding-top: 22px !important;
          min-height: 240px !important;
        }
        .swal2-html-container { 
          color: #E5E7EB !important; 
          font-weight: 600; 
        }
        .swal2-actions { gap: 12px !important; }
        .swal2-confirm-custom { 
          background: linear-gradient(180deg, #7EDD7E 0%, #57C957 100%) !important; 
          color: #0B0B0C !important; 
          border: 2px solid #175817 !important; 
          border-radius: 12px !important; 
          padding: 10px 28px !important;
          min-width: 160px !important;
          justify-content: center !important;
        }
        .swal2-confirm-custom:hover { filter: brightness(0.95) !important; }
        .swal2-cancel-custom { 
          background: transparent !important; 
          color: #79DB79 !important; 
          border: 2px solid #175817 !important; 
          border-radius: 12px !important; 
          padding: 10px 28px !important;
          min-width: 160px !important;
          justify-content: center !important;
        }
        .swal2-cancel-custom:hover { background: rgba(23,88,23,0.15) !important; }
        .swal2-image.logo { width: 140px; height: auto; margin: 12px auto 12px !important; }
      `}</style>
      {/* Mobile Sidebar Overlay */}
      {sidebarOpen && (
        <div 
          className="fixed inset-0 bg-black/30 backdrop-blur-sm z-40 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Sidebar */}
      <div className={`fixed inset-y-0 left-0 z-50 transform transition-transform duration-300 ease-in-out lg:translate-x-0 ${
        sidebarOpen ? 'translate-x-0' : '-translate-x-full'
      } lg:sticky lg:top-0 lg:h-screen`}>
        <div className={`flex flex-col h-screen bg-[#09090B] border-r border-[#1D2027] shadow-xl ${
          sidebarCollapsed ? 'w-16' : 'w-64'
        }`}>
          {/* Sidebar Header */}
          <div className="flex items-center justify-between p-4 border-b border-[#1D2027]">
            {!sidebarCollapsed && (
              <div className="flex items-center space-x-2">
                <img src="/Astra.png" alt="Astra" className="w-14 h-10" />
                <span className="text-xl font-extrabold tracking-tight text-gray-100">Astra</span>
              </div>
            )}
            <button
              onClick={() => setSidebarCollapsed(!sidebarCollapsed)}
              className="hidden lg:flex p-2 rounded-lg hover:bg-[#1D2027] transition-colors text-gray-200"
            >
              {sidebarCollapsed ? <Menu className="w-4 h-4" /> : <X className="w-4 h-4" />}
            </button>
            <button
              onClick={() => setSidebarOpen(false)}
              className="lg:hidden p-2 rounded-lg hover:bg-[#1D2027] transition-colors text-gray-200"
            >
              <X className="w-4 h-4" />
            </button>
          </div>

          {/* Navigation */}
          <nav className="flex-1 p-4 space-y-2">
            {navigationItems.map((item) => {
              const Icon = item.icon;
              return (
                <button
                  key={item.id}
                  onClick={() => {
                    setActiveTab(item.id);
                    setSidebarOpen(false);
                  }}
                  className={`w-full flex items-center space-x-3 px-3 py-3 rounded-xl transition-all duration-200 ${
                    activeTab === item.id
                      ? `${item.bgColor} ${item.color} shadow-sm`
                      : 'text-gray-300 hover:bg-[#1D2027] hover:text-[#79DB79]'
                  }`}
                >
                  <Icon className={`${sidebarCollapsed ? 'w-6 h-6' : 'w-5 h-5'} ${activeTab === item.id ? item.color : 'text-gray-400'}`} />
                  {!sidebarCollapsed && (
                    <span className="font-medium text-gray-200">{item.label}</span>
                  )}
                </button>
              );
            })}
          </nav>

          {/* Bottom User Section (ChatGPT style) */}
          <div className="p-4 border-t border-[#1D2027]" style={{ background: '#09090B' }}>
            <div className="flex items-center space-x-3 mb-3">
              <div className="w-9 h-9 rounded-full flex items-center justify-center text-white font-semibold border border-[#1D2027]" style={{ background: 'linear-gradient(180deg, #7EDD7E 0%, #57C957 100%)' }}>
                {userInitial}
              </div>
              {!sidebarCollapsed && (
                <div className="min-w-0">
                  <div className="text-xs text-gray-400">Signed in as</div>
                  <div className="text-sm font-medium text-gray-200 truncate" title={user?.email || ''}>{user?.email || 'User'}</div>
                </div>
              )}
            </div>
            {!sidebarCollapsed && (
              <button
                onClick={handleLogout}
                className="w-full px-3 py-2 rounded-xl text-sm font-semibold bg-[#1D2027] text-gray-200 hover:bg-[#121318] border border-[#1D2027] transition-colors"
              >
                Logout
              </button>
            )}
            {sidebarCollapsed && (
              <button
                onClick={handleLogout}
                className="w-full mt-2 p-2 rounded-lg text-xs font-semibold bg-[#1D2027] text-gray-200 hover:bg-[#121318] border border-[#1D2027] transition-colors"
                title="Logout"
              >
                <LogOut className="w-4 h-4 mx-auto" />
              </button>
            )}
          </div>
        </div>
      </div>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top Bar */}
        <div className="bg-[#121318]/80 backdrop-blur-md border-b border-[#1D2027] sticky top-0 z-30">
          <div className="flex items-center justify-between px-3 py-2 md:px-4 md:py-3">
            <div className="flex items-center space-x-3">
              <button
                onClick={() => setSidebarOpen(v => !v)}
                className="lg:hidden p-2 rounded-lg hover:bg-[#1D2027] transition-colors text-gray-200"
                aria-label={sidebarOpen ? 'Close menu' : 'Open menu'}
              >
                {sidebarOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
              </button>
            </div>
            {/* Profile dropdown removed; handled in sidebar bottom */}
          </div>
        </div>

        {/* Page Content */}
        <div className="flex-1 p-3 md:p-4">

          {/* Tab Content */}
          <div className="min-h-[calc(100vh-180px)]">
            {activeTab === 'chat' && <ChatInterface />}
            {activeTab === 'history' && <ContentHistory />}
            {activeTab === 'posts' && <MyPosts />}
            {activeTab === 'news' && (
              <div className="max-w-6xl mx-auto p-4">
                <NewsDisplay />
              </div>
            )}
            {activeTab === 'social' && (
              <div className="max-w-4xl mx-auto">
                <div className="bg-[#121318]/90 backdrop-blur-sm rounded-2xl shadow-sm border border-[#1D2027] p-4 md:p-8">
                  <div className="text-center mb-8">
                    <div className="w-16 h-16 mx-auto mb-4 rounded-full flex items-center justify-center" style={{ background: '#1D2027' }}>
                      <Share2 className="w-8 h-8 text-[#79DB79]" />
                    </div>
                    <h2 className="text-2xl font-bold text-gray-100 mb-2">Social Media Connections</h2>
                    <p className="text-gray-300">Connect your social media accounts to enable direct publishing</p>
                    

                  </div>

                  <div className="grid gap-4 md:gap-6 md:grid-cols-2">
                    {updatedSocialPlatforms.map((platform) => {
                      const IconComponent = platform.icon;
                      return (
                        <div
                          key={platform.id}
                          className={`relative overflow-hidden rounded-xl border-2 border-[#1D2027] bg-[#121318] shadow-sm hover:shadow-md transition-all duration-200`}
                        >
                          <div className="p-4 md:p-6">
                                                         {/* Header Section */}
                             <div className="mb-4 md:mb-6">
                               <div className="flex items-center space-x-4 mb-4">
                                 <div className={`w-12 h-12 md:w-16 md:h-16 rounded-xl flex items-center justify-center shadow-sm`} style={{ background: '#1D2027' }}>
                                   <IconComponent className={`w-6 h-6 md:w-8 md:h-8 text-[#79DB79]`} />
                                 </div>
                                 <div className="flex-1">
                                   <div className="flex items-center space-x-3 mb-2">
                                     <h3 className="text-lg md:text-xl font-bold text-gray-100">{platform.name}</h3>
                                     {platform.connected && (
                                       <div className="flex items-center space-x-2">
                                         <div className="w-3 h-3 bg-green-500 rounded-full"></div>
                                         <span className="text-sm font-semibold text-[#79DB79]">Connected</span>
                                       </div>
                                     )}
                                     {!platform.connected && (
                                       <span className="text-sm font-semibold text-gray-400">Not Connected</span>
                                     )}
                                   </div>
                                   
                                   {/* Connected User Info */}
                                   {platform.connected && platform.profileInfo && (
                                     <div className="flex items-center space-x-3 px-3 md:px-4 py-3 rounded-lg border border-[#1D2027]" style={{ background: '#1D2027' }}>

                                       {/* Profile Picture */}
                                       <div className="flex-shrink-0">
                                         {platform.profileInfo.profile_picture_url || platform.profileInfo.picture || platform.profileInfo.profile_image_url ? (
                                           <>
                                             <img
                                               src={platform.profileInfo.profile_picture_url || platform.profileInfo.picture || platform.profileInfo.profile_image_url}
                                               alt={`${platform.name} Profile`}
                                               className="w-12 h-12 md:w-16 md:h-16 rounded-full border-2 border-white shadow-sm object-cover"
                                               onError={(e) => {
                                                 // Fallback to initials if image fails to load
                                                 e.target.style.display = 'none';
                                                 e.target.nextSibling.style.display = 'flex';
                                               }}

                                             />
                                             {/* Fallback initials circle - hidden by default, shown on image error */}
                                             <div 
                                               className="w-12 h-12 md:w-16 md:h-16 rounded-full flex items-center justify-center border-2 border-white shadow-sm"
                                               style={{ display: 'none', background: '#175817' }}
                                             >
                                               <span className="text-white font-semibold text-sm">
                                                 {(() => {
                                                   const name = platform.profileInfo.localizedFirstName && platform.profileInfo.localizedLastName
                                                     ? `${platform.profileInfo.localizedFirstName} ${platform.profileInfo.localizedLastName}`
                                                     : platform.profileInfo.name
                                                     ? platform.profileInfo.name
                                                     : platform.profileInfo.given_name && platform.profileInfo.family_name
                                                     ? `${platform.profileInfo.given_name} ${platform.profileInfo.family_name}`
                                                     : 'You';
                                                   return name.split(' ').map(n => n[0]).join('').substring(0, 2).toUpperCase();
                                                 })()}
                                               </span>
                                             </div>
                                           </>
                                         ) : (
                                          /* Show initials when no profile image URL */
                                          <div className="w-12 h-12 md:w-16 md:h-16 rounded-full flex items-center justify-center border-2 border-white shadow-sm" style={{ background: '#175817' }}>
                                            <span className="text-white font-semibold text-sm">
                                              {(() => {
                                                const name = platform.profileInfo.localizedFirstName && platform.profileInfo.localizedLastName
                                                  ? `${platform.profileInfo.localizedFirstName} ${platform.profileInfo.localizedLastName}`
                                                  : platform.profileInfo.name
                                                  ? platform.profileInfo.name
                                                  : platform.profileInfo.given_name && platform.profileInfo.family_name
                                                  ? `${platform.profileInfo.given_name} ${platform.profileInfo.family_name}`
                                                  : 'You';
                                                return name.split(' ').map(n => n[0]).join('').substring(0, 2).toUpperCase();
                                              })()}
                                            </span>
                                          </div>
                                         )}
                                       </div>
                                       
                                       {/* Connected as text */}
                                       <div className="flex-1">
                                         <p className="text-sm text-gray-300 font-medium">Connected as:</p>
                                         <p className="text-sm md:text-base font-bold text-gray-100">
                                           {
                                             platform.profileInfo.localizedFirstName && platform.profileInfo.localizedLastName
                                               ? `${platform.profileInfo.localizedFirstName} ${platform.profileInfo.localizedLastName}`
                                               : platform.profileInfo.name
                                               ? platform.profileInfo.name
                                               : platform.profileInfo.given_name && platform.profileInfo.family_name
                                               ? `${platform.profileInfo.given_name} ${platform.profileInfo.family_name}`
                                               : platform.profileInfo.username
                                               ? `@${platform.profileInfo.username}`
                                               : `Your ${platform.name} Account`
                                           }
                                         </p>
                                       </div>
                                     </div>
                                   )}
                                 </div>
                               </div>
                             </div>

                            {/* Status Section */}
                            <div className="mb-6">
                              <div className="flex items-center justify-between py-3 px-4 rounded-xl" style={{ background: '#1D2027' }}>
                                <span className="text-sm font-semibold text-gray-300">Status:</span>
                                <span className={`text-sm font-bold ${platform.connected ? 'text-[#79DB79]' : 'text-gray-400'}`}>
                                  {platform.connected ? 'Active' : 'Inactive'}
                                </span>
                              </div>
                            </div>

                            {/* Action Button */}
                            <div>
                              {platform.connected ? (
                                <div className="space-y-2">

                                  <button
                                    onClick={() => handleDisconnect(platform.id)}
                                    className="w-full px-4 py-3 rounded-xl transition-all duration-200 font-semibold bg-red-900/20 hover:bg-red-900/30 text-red-400 border-2 border-red-900/30 hover:border-red-900/40"
                                  >
                                    Disconnect
                                  </button>
                                </div>
                              ) : (
                                (platform.id === 'instagram' || platform.id === 'facebook') ? (
                                  <button
                                    disabled
                                    className="w-full px-4 py-3 rounded-xl transition-all duration-200 font-semibold bg-[#1D2027] text-gray-500 border-2 border-[#1D2027] cursor-not-allowed"
                                  >
                                    Coming Soon
                                  </button>
                                ) : (
                                  <button
                                    onClick={() => handleConnect(platform.id)}
                                    className="w-full px-4 py-3 rounded-xl transition-all duration-200 font-semibold text-black border-2 border-[#175817] hover:shadow-lg transform hover:scale-[1.01]"
                                    style={{ background: 'linear-gradient(180deg, #7EDD7E 0%, #57C957 100%)' }}
                                  >
                                    {`Connect ${platform.name}`}
                                  </button>
                                )
                              )}
                            </div>
                          </div>
                        </div>
                      );
                    })}
                  </div>

                  <div className="mt-8 p-4 rounded-xl border" style={{ background: '#1D2027', borderColor: '#1D2027' }}>
                    <div className="flex items-start space-x-3">
                      <div className="w-6 h-6 rounded-full flex items-center justify-center flex-shrink-0 mt-0.5" style={{ background: '#175817' }}>
                        <span className="text-white text-sm font-bold">i</span>
                      </div>
                      <div>
                        <h4 className="font-medium text-gray-100 mb-1">Why Connect Your Accounts?</h4>
                        <p className="text-sm text-gray-300">
                          Connected accounts enable direct publishing from Simbli. Instead of copying and pasting, 
                          you can publish your AI-generated content with a single click, including images and hashtags.
                        </p>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            )}
            {activeTab === 'analytics' && (
              <div className="text-center py-20 text-gray-500">
                <BarChart3 className="w-16 h-16 mx-auto mb-4" style={{ color: '#79DB79' }} />
                <h3 className="text-lg font-medium mb-2">Analytics Coming Soon</h3>
                <p>Track your content performance and engagement metrics</p>
              </div>
            )}
            {activeTab === 'templates' && (
              <div className="text-center py-20 text-gray-500">
                <Palette className="w-16 h-16 mx-auto mb-4" style={{ color: '#79DB79' }} />
                <h3 className="text-lg font-medium mb-2">Templates Coming Soon</h3>
                <p>Save and reuse your favorite content templates</p>
              </div>
            )}
          </div>
        </div>
      </div>


    </div>
  );
};

export default Dashboard;
