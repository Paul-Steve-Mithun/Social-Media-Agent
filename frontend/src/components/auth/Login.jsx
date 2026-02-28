import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from '../../contexts/AuthContext';
import { Eye, EyeOff, Mail, Lock, ArrowRight, Zap, Shield, Users } from 'lucide-react';

const Login = () => {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  
  const { login, googleLogin } = useAuth();
  const navigate = useNavigate();

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!email || !password) {
      return;
    }

    setLoading(true);
    const success = await login(email, password);
    setLoading(false);
    
    if (success) {
      navigate('/dashboard', { replace: true });
    }
  };

  const handleGoogleLogin = async () => {
    try {
      // Initialize Google Sign-In
      if (window.google) {
        const google = window.google;
        google.accounts.id.initialize({
          client_id: 'YOUR_GOOGLE_CLIENT_ID', // Replace with your Google Client ID
          callback: async (response) => {
            const success = await googleLogin(response.credential);
            if (success) {
              navigate('/dashboard');
            }
          }
        });
        google.accounts.id.prompt();
      } else {
        // Handle Google Sign-In not available silently
      }
    } catch (error) {
      // Handle Google login failure silently
    }
  };

  return (
    <div className="h-screen overflow-hidden flex items-center justify-center bg-[#0B0C14] px-4 sm:px-6 lg:px-8 relative">
      {/* Background Elements */}
      <div className="absolute inset-0 overflow-hidden">
        <div className="absolute -top-40 -right-40 w-80 h-80 bg-[#1D2027] rounded-full blur-3xl"></div>
        <div className="absolute -bottom-40 -left-40 w-80 h-80 bg-[#1D2027] rounded-full blur-3xl"></div>
        <div className="absolute top-1/2 left-1/2 transform -translate-x-1/2 -translate-y-1/2 w-96 h-96 bg-[#121318] rounded-full blur-3xl"></div>
      </div>

      <div className="max-w-md w-full space-y-6 relative z-10">
        {/* Header */}
        <div className="text-center">
          <div className="w-14 h-14 mx-auto mb-4 bg-[#121318] rounded-2xl flex items-center justify-center shadow-2xl border border-[#1D2027]">
            <img src="/Astra.png" alt="Astra" className="w-10 h-10 object-contain" />
          </div>
          <h2 className="text-2xl font-bold text-gray-100 mb-1">
            Welcome Back
          </h2>
          <p className="text-sm text-gray-400">
            Sign in to your <span className="font-extrabold tracking-tight text-gray-100">Astra</span> account
          </p>
        </div>
        
        {/* Login Form */}
        <div className="bg-[#121318]/90 backdrop-blur-xl py-6 px-6 shadow-xl rounded-2xl border border-[#1D2027]">
          <form className="space-y-4" onSubmit={handleSubmit}>
            {/* Email Field */}
            <div className="space-y-2">
              <label htmlFor="email" className="flex items-center space-x-2 text-sm font-semibold text-gray-300">
                <Mail className="w-4 h-4 text-[#79DB79]" />
                <span>Email Address</span>
              </label>
              <div className="relative group">
                <div className="absolute inset-y-0 left-0 pl-4 flex items-center pointer-events-none">
                  <Mail className="h-5 w-5 text-gray-500 group-focus-within:text-[#79DB79] transition-colors" />
                </div>
                <input
                  id="email"
                  name="email"
                  type="email"
                  autoComplete="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="appearance-none block w-full pl-12 pr-4 py-3 border border-[#1D2027] rounded-xl placeholder-gray-500 focus:outline-none focus:ring-4 focus:ring-[#79DB79]/20 focus:border-[#79DB79] transition-all duration-200 bg-[#0B0C14] text-gray-100"
                  placeholder="Enter your email address"
                />
              </div>
            </div>

            {/* Password Field */}
            <div className="space-y-2">
              <label htmlFor="password" className="flex items-center space-x-2 text-sm font-semibold text-gray-300">
                <Lock className="w-4 h-4 text-[#79DB79]" />
                <span>Password</span>
              </label>
              <div className="relative group">
                <div className="absolute inset-y-0 left-0 pl-4 flex items-center pointer-events-none">
                  <Lock className="h-5 w-5 text-gray-500 group-focus-within:text-[#79DB79] transition-colors" />
                </div>
                <input
                  id="password"
                  name="password"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete="current-password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="appearance-none block w-full pl-12 pr-12 py-3 border border-[#1D2027] rounded-xl placeholder-gray-500 focus:outline-none focus:ring-4 focus:ring-[#79DB79]/20 focus:border-[#79DB79] transition-all duration-200 bg-[#0B0C14] text-gray-100"
                  placeholder="Enter your password"
                />
                <button
                  type="button"
                  className="absolute inset-y-0 right-0 pr-4 flex items-center text-gray-400 hover:text-gray-300 transition-colors"
                  onClick={() => setShowPassword(!showPassword)}
                >
                  {showPassword ? (
                    <EyeOff className="h-5 w-5" />
                  ) : (
                    <Eye className="h-5" />
                  )}
                </button>
              </div>
            </div>

            {/* Submit Button */}
            <div className="pt-4">
              <button
                type="submit"
                disabled={loading}
                className="group relative w-full flex justify-center py-3 px-6 border border-transparent text-base font-semibold rounded-xl text-[#0B0C14] bg-[#79DB79] hover:bg-[#6ad26a] focus:outline-none focus:ring-4 focus:ring-[#79DB79]/30 disabled:opacity-50 disabled:cursor-not-allowed transition-all duration-300 shadow-xl hover:shadow-2xl transform hover:scale-[1.01]"
              >
                {loading ? (
                  <div className="flex items-center space-x-2">
                    <div className="animate-spin rounded-full h-5 w-5 border-b-2 border-white"></div>
                    <span>Signing in...</span>
                  </div>
                ) : (
                  <>
                    <span>Sign In</span>
                    <ArrowRight className="ml-2 h-5 w-5 group-hover:translate-x-1 transition-transform duration-200" />
                  </>
                )}
              </button>
            </div>
          </form>

          {/* Divider */}
          <div className="mt-4">
            <div className="relative">
              <div className="absolute inset-0 flex items-center">
                <div className="w-full border-t border-[#1D2027]" />
              </div>
              <div className="relative flex justify-center text-sm">
                <span className="px-4 bg-[#121318]/90 text-gray-400 font-medium">Or continue with</span>
              </div>
            </div>

            {/* Google Sign In */}
            <div className="mt-4">
              <button
                onClick={handleGoogleLogin}
                className="w-full inline-flex justify-center items-center py-3 px-6 border border-[#1D2027] rounded-xl shadow-sm bg-[#0F1117] text-gray-200 hover:bg-[#121318] transition-all duration-200 transform hover:scale-[1.01] group"
              >
                <svg className="w-6 h-6 mr-3 group-hover:scale-110 transition-transform duration-200" viewBox="0 0 24 24">
                  <path fill="#4285F4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"/>
                  <path fill="#34A853" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"/>
                  <path fill="#FBBC05" d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z"/>
                  <path fill="#EA4335" d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z"/>
                </svg>
                <span className="font-semibold">Sign in with Google</span>
              </button>
            </div>
          </div>

          {/* Sign Up Link */}
          <div className="mt-4 text-center">
            <p className="text-gray-400 text-sm">
              Don't have an account?{' '}
              <Link to="/register" className="font-semibold text-[#79DB79] hover:text-[#6ad26a] transition-colors hover:underline">
                Create one now
              </Link>
            </p>
          </div>
        </div>
        {/* Removed feature preview to avoid vertical overflow */}
      </div>
    </div>
  );
};

export default Login;
