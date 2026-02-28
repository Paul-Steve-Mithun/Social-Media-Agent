import React, { useState, useEffect } from 'react';
import { Link2, CheckCircle, AlertCircle, X, RefreshCw } from 'lucide-react';
import axios from 'axios';

const SocialConnections = ({ isOpen, onClose }) => {
  const [connections, setConnections] = useState([]);
  const [loading, setLoading] = useState(false);

  const platformConfig = {
    linkedin: {
      name: 'LinkedIn',
      icon: '💼',
      color: 'bg-blue-600',
      description: 'Share professional content and build your network'
    },
    twitter: {
      name: 'X (Twitter)',
      icon: '𝕏',
      color: 'bg-black',
      description: 'Share quick updates and engage with your audience'
    },
    instagram: {
      name: 'Instagram',
      icon: '📸',
      color: 'bg-pink-600',
      description: 'Share visual content and stories'
    },
    facebook: {
      name: 'Facebook',
      icon: '👥',
      color: 'bg-blue-700',
      description: 'Connect with friends and share updates'
    }
  };

  useEffect(() => {
    if (isOpen) {
      fetchConnections();
    }
  }, [isOpen]);

  useEffect(() => {
    // Check for LinkedIn and X connection success/error from URL params
    const urlParams = new URLSearchParams(window.location.search);
    const linkedinConnected = urlParams.get('linkedin_connected');
    const linkedinError = urlParams.get('linkedin_error');
    const xConnected = urlParams.get('x_connected') === 'true';
    const xError = urlParams.get('x_error') === 'true';
    const facebookConnected = urlParams.get('facebook_connected');
    const facebookError = urlParams.get('facebook_error');
    const errorMessage = urlParams.get('error_message');

    // Logging to verify OAuth state in modal
    console.log('[OAuth][Modal] URL Params', {
      linkedinConnected,
      linkedinError,
      xConnected,
      xError,
      facebookConnected,
      facebookError,
      errorMessage
    });

    if (linkedinConnected === 'true' || xConnected || facebookConnected === 'true') {
      fetchConnections(); // Refresh connections
      // Clean up URL
      window.history.replaceState({}, document.title, window.location.pathname);
    }

    if (linkedinError === 'true' || xError || facebookError === 'true') {
      // Clean up URL
      window.history.replaceState({}, document.title, window.location.pathname);
    }
  }, []);

  const fetchConnections = async () => {
    setLoading(true);
    try {
      const response = await axios.get('/auth/social-connections');
      console.log('[Modal] /auth/social-connections payload:', response.data);
      console.log('[Modal] Raw connections data:', JSON.stringify(response.data, null, 2));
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
      setConnections(normalized);
    } catch (error) {
      console.error('Failed to fetch social connections:', error);
    } finally {
      setLoading(false);
    }
  };

  const handleConnect = async (platform) => {
    const token = localStorage.getItem('access-token');
    const authHeaders = token ? { Authorization: `Bearer ${token}` } : {};
    console.log('[Modal][Connect] Platform:', platform, 'Auth header set:', !!token);

    if (platform === 'linkedin') {
      try {
        const response = await axios.get('/auth/linkedin/connect', { headers: authHeaders });
        // Redirect to LinkedIn OAuth
        window.location.href = response.data.auth_url;
      } catch (error) {
        console.error('LinkedIn connection failed:', error?.response?.status, error?.response?.data || error?.message);
      }
    } else if (platform === 'twitter') {
      try {
        const response = await axios.get('/auth/x/connect', { headers: authHeaders });
        // Redirect to X OAuth
        window.location.href = response.data.auth_url;
      } catch (error) {
        console.error('X connection failed:', error?.response?.status, error?.response?.data || error?.message);
      }
    } else if (platform === 'facebook') {
      try {
        const response = await axios.get('/auth/facebook/connect', { headers: authHeaders });
        // Redirect to Facebook OAuth
        window.location.href = response.data.auth_url;
      } catch (error) {
        console.error('Facebook connection failed:', error?.response?.status, error?.response?.data || error?.message);
      }
    } else {
      // Handle platform not available
    }
  };

  const handleDisconnect = async (platform) => {
    const token = localStorage.getItem('access-token');
    const authHeaders = token ? { Authorization: `Bearer ${token}` } : {};

    if (platform === 'linkedin') {
      try {
        await axios.delete('/auth/linkedin/disconnect', { headers: authHeaders });
        fetchConnections(); // Refresh connections
      } catch (error) {
        console.error('LinkedIn disconnection failed:', error?.response?.status, error?.response?.data || error?.message);
      }
    } else if (platform === 'twitter') {
      try {
        // Get the connection ID first
        const connection = connections.find(conn => conn.platform === 'twitter');
        console.log('X disconnect - Found connection:', connection);
        
        if (connection && connection.id) {
          console.log('X disconnect - Attempting to disconnect with ID:', connection.id);
          await axios.delete(`/auth/x/connections/${connection.id}`, { headers: authHeaders });
          console.log('X disconnect - Success, refreshing connections');
          fetchConnections(); // Refresh connections
        } else {
          console.error('X disconnect - No connection found or no ID:', connection);
        }
      } catch (error) {
        console.error('X disconnection failed:', error?.response?.status, error?.response?.data || error?.message);
        console.error('Full error:', error);
      }
    } else if (platform === 'facebook') {
      try {
        // Get the connection ID first
        const connection = connections.find(conn => conn.platform === 'facebook');
        if (connection && connection.id) {
          await axios.delete(`/auth/facebook/connections/${connection.id}`, { headers: authHeaders });
          fetchConnections(); // Refresh connections
        }
      } catch (error) {
        console.error('Facebook disconnection failed:', error?.response?.status, error?.response?.data || error?.message);
      }
    }
  };



  const getConnectionStatus = (platform) => {
    const connection = connections.find(conn => conn.platform === platform);
    return connection || { platform, is_connected: false };
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 bg-black/60 z-50 flex items-center justify-center p-4">
      <div className="bg-[#121318]/95 rounded-2xl shadow-2xl max-w-2xl w-full max-h-[90vh] overflow-y-auto border border-[#1D2027] text-gray-200">
        {/* Header */}
        <div className="sticky top-0 bg-[#121318] rounded-t-2xl border-b border-[#1D2027] p-6 flex items-center justify-between">
          <div className="flex items-center space-x-3">
            <div className="w-10 h-10 bg-[#1D2027] rounded-full flex items-center justify-center border border-[#1D2027]">
              <Link2 className="w-5 h-5 text-[#79DB79]" />
            </div>
            <div>
              <h2 className="text-xl font-semibold text-gray-100">Social Media Connections</h2>
              <p className="text-sm text-gray-400">Connect your accounts to publish content directly</p>
            </div>
          </div>
          <div className="flex items-center space-x-2">
            <button
              onClick={onClose}
              className="w-8 h-8 bg-[#1D2027] rounded-full flex items-center justify-center hover:bg-[#121318] transition-colors border border-[#1D2027] text-gray-300"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        </div>

        {/* Content */}
        <div className="p-6">
          {loading ? (
            <div className="flex items-center justify-center py-8">
              <RefreshCw className="w-6 h-6 animate-spin" style={{ color: '#79DB79' }} />
              <span className="ml-2 text-gray-400">Loading connections...</span>
            </div>
          ) : (
            <div className="space-y-4">
              {Object.entries(platformConfig).map(([platform, config]) => {
                const connectionStatus = getConnectionStatus(platform);
                const isConnected = connectionStatus.is_connected;
                


                return (
                  <div key={platform} className="border border-[#1D2027] rounded-xl p-4 hover:border-[#175817]/50 transition-colors bg-[#1D2027]">
                    <div className="flex items-center justify-between">
                      <div className="flex items-center space-x-4">
                        <div className={`w-12 h-12 ${config.color} rounded-lg flex items-center justify-center text-white text-xl`}>
                          {config.icon}
                        </div>
                        <div>
                          <h3 className="font-semibold text-gray-100 flex items-center space-x-2">
                            <span>{config.name}</span>
                            {isConnected && (
                              <CheckCircle className="w-4 h-4" style={{ color: '#79DB79' }} />
                            )}
                          </h3>
                          <p className="text-sm text-gray-300">{config.description}</p>
                          {isConnected && connectionStatus.profile_info && (
                            <div className="flex items-center space-x-2 mt-1">
                              <div className="flex-shrink-0">
                                {connectionStatus.profile_info?.profile_image_url ? (
                                  <>
                                    <img 
                                      src={connectionStatus.profile_info.profile_image_url} 
                                      alt="Profile" 
                                      className="w-12 h-12 rounded-full object-cover border border-[#1D2027]"
                                      onError={(e) => {
                                        // Hide the image and show fallback
                                        e.target.style.display = 'none';
                                        e.target.nextSibling.style.display = 'flex';
                                      }}

                                    />
                                    {/* Fallback initials circle - hidden by default, shown on image error */}
                                    <div 
                                      className="w-12 h-12 rounded-full flex items-center justify-center border border-[#1D2027]"
                                      style={{ background: '#175817', display: 'none' }}
                                    >
                                      <span className="text-white font-semibold text-xs">
                                        {(() => {
                                          const name = connectionStatus.profile_info?.localizedFirstName && connectionStatus.profile_info?.localizedLastName
                                            ? `${connectionStatus.profile_info.localizedFirstName} ${connectionStatus.profile_info.localizedLastName}`
                                            : connectionStatus.profile_info?.name
                                            ? connectionStatus.profile_info.name
                                            : connectionStatus.profile_info?.given_name && connectionStatus.profile_info?.family_name
                                            ? `${connectionStatus.profile_info.given_name} ${connectionStatus.profile_info.family_name}`
                                            : 'You';
                                          return name.split(' ').map(n => n[0]).join('').substring(0, 2).toUpperCase();
                                        })()}
                                      </span>
                                    </div>
                                  </>
                                ) : (
                                  /* Show initials when no profile image URL */
                                  <div className="w-12 h-12 rounded-full flex items-center justify-center border border-[#1D2027]" style={{ background: '#175817' }}>
                                    <span className="text-white font-semibold text-xs">
                                      {(() => {
                                        const name = connectionStatus.profile_info?.localizedFirstName && connectionStatus.profile_info?.localizedLastName
                                          ? `${connectionStatus.profile_info.localizedFirstName} ${connectionStatus.profile_info.localizedLastName}`
                                          : connectionStatus.profile_info?.name
                                          ? connectionStatus.profile_info.name
                                          : connectionStatus.profile_info?.given_name && connectionStatus.profile_info?.family_name
                                          ? `${connectionStatus.profile_info.given_name} ${connectionStatus.profile_info.family_name}`
                                          : 'You';
                                        return name.split(' ').map(n => n[0]).join('').substring(0, 2).toUpperCase();
                                      })()}
                                    </span>
                                  </div>
                                )}
                              </div>
                              <p className="text-xs" style={{ color: '#79DB79' }}>
                                Connected as: {
                                  connectionStatus.profile_info?.localizedFirstName && connectionStatus.profile_info?.localizedLastName
                                    ? `${connectionStatus.profile_info.localizedFirstName} ${connectionStatus.profile_info.localizedLastName}`
                                    : connectionStatus.profile_info?.name
                                    ? connectionStatus.profile_info.name
                                    : connectionStatus.profile_info?.username
                                    ? `@${connectionStatus.profile_info.username}`
                                    : 'Your Account'
                                }
                              </p>
                            </div>
                          )}
                        </div>
                      </div>

                      <div className="flex items-center space-x-2">
                        {isConnected ? (
                          <>
                            <span className="text-xs px-2 py-1 rounded-full border border-[#175817]/50" style={{ background: 'rgba(23,88,23,0.3)', color: '#79DB79' }}>
                              Connected
                            </span>

                            {(platform === 'linkedin' || platform === 'twitter') && (
                              <button
                                onClick={() => handleDisconnect(platform)}
                                className="text-xs px-3 py-1 rounded-full transition-colors border-2 bg-red-900/20 hover:bg-red-900/30 text-red-400 border-red-900/30 hover:border-red-900/40"
                              >
                                Disconnect
                              </button>
                            )}
                          </>
                        ) : (
                          platform === 'instagram' || platform === 'facebook' ? (
                            <button
                              disabled
                              className="flex items-center justify-center w-32 px-4 py-2 rounded-lg text-sm font-medium bg-[#1D2027] text-gray-500 border border-[#1D2027] cursor-not-allowed"
                            >
                              Coming Soon
                            </button>
                          ) : (
                            <button
                              onClick={() => handleConnect(platform)}
                              className="flex items-center space-x-2 text-black px-4 py-2 rounded-lg transition-all text-sm font-medium border border-[#175817] hover:shadow-lg transform hover:scale-[1.02]"
                              style={{ background: 'linear-gradient(180deg, #7EDD7E 0%, #57C957 100%)' }}
                            >
                              <Link2 className="w-4 h-4" />
                              <span>Connect</span>
                            </button>
                          )
                        )}
                      </div>
                    </div>

                    {/* Connection Benefits */}
                    {(platform === 'linkedin' || platform === 'twitter') && !isConnected && (
                      <div className={`mt-3 p-3 rounded-lg border bg-[#1D2027] border-[#1D2027]`}>
                        <div className="flex items-start space-x-2">
                          <AlertCircle className="w-4 h-4 mt-0.5 text-gray-300" />
                          <div className="text-sm text-gray-300">
                            <p className="font-medium">Why connect {platform === 'linkedin' ? 'LinkedIn' : 'X (Twitter)'}?</p>
                            <ul className="mt-1 space-y-1 text-xs">
                              <li>• Publish content directly from Simbli</li>
                              <li>• No need to copy-paste content manually</li>
                              <li>• Maintain consistent posting schedule</li>
                            </ul>
                          </div>
                        </div>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}

          {/* Footer */}
          <div className="mt-6 p-4 bg-[#1D2027] rounded-lg border border-[#1D2027]">
            <p className="text-sm text-gray-400 text-center">
              🔒 Your account credentials are securely stored and only used for publishing content on your behalf.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
};

export default SocialConnections;
