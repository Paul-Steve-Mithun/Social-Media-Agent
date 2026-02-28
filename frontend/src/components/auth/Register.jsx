import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from '../../contexts/AuthContext';
import { Eye, EyeOff, Mail, Lock, User, ArrowRight, Zap, Shield, Users, CheckCircle } from 'lucide-react';

const Register = () => {
  const [formData, setFormData] = useState({
    name: '',
    email: '',
    password: '',
    confirmPassword: ''
  });
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  
  const { register } = useAuth();
  const navigate = useNavigate();

  const handleChange = (e) => {
    setFormData({
      ...formData,
      [e.target.name]: e.target.value
    });
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    
    if (!formData.name || !formData.email || !formData.password || !formData.confirmPassword) {
      return;
    }

    if (formData.password !== formData.confirmPassword) {
      return;
    }

    if (formData.password.length < 6) {
      return;
    }

    setLoading(true);
    const success = await register({
      name: formData.name,
      email: formData.email,
      password: formData.password
    });
    setLoading(false);
    
    if (success) {
      navigate('/login');
    }
  };

  const passwordStrength = () => {
    const { password } = formData;
    if (password.length === 0) return { score: 0, color: 'gray', text: '' };
    if (password.length < 6) return { score: 1, color: 'red', text: 'Too short' };
    if (password.length < 8) return { score: 2, color: 'orange', text: 'Weak' };
    if (password.length < 10) return { score: 3, color: 'yellow', text: 'Fair' };
    if (password.length < 12) return { score: 4, color: 'blue', text: 'Good' };
    return { score: 5, color: 'green', text: 'Strong' };
  };

  const strength = passwordStrength();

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
          <h2 className="text-2xl font-bold text-gray-100 mb-1">Join <span className="font-extrabold tracking-tight text-gray-100">Astra</span></h2>
          <p className="text-sm text-gray-400">
            Create your account and start creating amazing content
          </p>
        </div>
        
        {/* Registration Form */}
        <div className="bg-[#121318]/90 backdrop-blur-xl py-6 px-6 shadow-xl rounded-2xl border border-[#1D2027]">
          <form className="space-y-4" onSubmit={handleSubmit}>
            {/* Name Field */}
            <div className="space-y-2">
              <label htmlFor="name" className="flex items-center space-x-2 text-sm font-semibold text-gray-300">
                <User className="w-4 h-4 text-[#79DB79]" />
                <span>Full Name</span>
              </label>
              <div className="relative group">
                <div className="absolute inset-y-0 left-0 pl-4 flex items-center pointer-events-none">
                  <User className="h-5 w-5 text-gray-500 group-focus-within:text-[#79DB79] transition-colors" />
                </div>
                <input
                  id="name"
                  name="name"
                  type="text"
                  autoComplete="name"
                  required
                  value={formData.name}
                  onChange={handleChange}
                  className="appearance-none block w-full pl-12 pr-4 py-3 border border-[#1D2027] rounded-xl placeholder-gray-500 focus:outline-none focus:ring-4 focus:ring-[#79DB79]/20 focus:border-[#79DB79] transition-all duration-200 bg-[#0B0C14] text-gray-100"
                  placeholder="Enter your full name"
                />
              </div>
            </div>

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
                  value={formData.email}
                  onChange={handleChange}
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
                  autoComplete="new-password"
                  required
                  value={formData.password}
                  onChange={handleChange}
                  className="appearance-none block w-full pl-12 pr-12 py-3 border border-[#1D2027] rounded-xl placeholder-gray-500 focus:outline-none focus:ring-4 focus:ring-[#79DB79]/20 focus:border-[#79DB79] transition-all duration-200 bg-[#0B0C14] text-gray-100"
                  placeholder="Create a strong password"
                />
                <button
                  type="button"
                  className="absolute inset-y-0 right-0 pr-4 flex items-center text-gray-400 hover:text-gray-300 transition-colors"
                  onClick={() => setShowPassword(!showPassword)}
                >
                  {showPassword ? (
                    <EyeOff className="h-5 w-5" />
                  ) : (
                    <Eye className="h-5 w-5" />
                  )}
                </button>
              </div>
              
              {/* Password Strength Indicator */}
              {formData.password.length > 0 && (
                <div className="space-y-2">
                  <div className="flex space-x-1">
                    {[1, 2, 3, 4, 5].map((level) => (
                      <div
                        key={level}
                        className={`h-2 flex-1 rounded-full transition-all duration-300 ${
                          level <= strength.score
                            ? strength.color === 'red'
                              ? 'bg-red-500'
                              : strength.color === 'orange'
                              ? 'bg-orange-500'
                              : strength.color === 'yellow'
                              ? 'bg-yellow-500'
                              : strength.color === 'blue'
                              ? 'bg-blue-500'
                              : 'bg-green-500'
                            : 'bg-[#1D2027]'
                        }`}
                      />
                    ))}
                  </div>
                  <div className="flex items-center space-x-2 text-xs">
                    <span className={`font-medium ${
                      strength.color === 'red' ? 'text-red-500' :
                      strength.color === 'orange' ? 'text-orange-500' :
                      strength.color === 'yellow' ? 'text-yellow-500' :
                      strength.color === 'blue' ? 'text-blue-500' :
                      strength.color === 'green' ? 'text-green-500' : 'text-gray-400'
                    }`}>
                      {strength.text}
                    </span>
                    {strength.score >= 4 && (
                      <CheckCircle className="w-4 h-4 text-[#79DB79]" />
                    )}
                  </div>
                </div>
              )}
            </div>

            {/* Confirm Password Field */}
            <div className="space-y-2">
              <label htmlFor="confirmPassword" className="flex items-center space-x-2 text-sm font-semibold text-gray-300">
                <Lock className="w-4 h-4 text-[#79DB79]" />
                <span>Confirm Password</span>
              </label>
              <div className="relative group">
                <div className="absolute inset-y-0 left-0 pl-4 flex items-center pointer-events-none">
                  <Lock className="h-5 w-5 text-gray-500 group-focus-within:text-[#79DB79] transition-colors" />
                </div>
                <input
                  id="confirmPassword"
                  name="confirmPassword"
                  type={showConfirmPassword ? 'text' : 'password'}
                  autoComplete="new-password"
                  required
                  value={formData.confirmPassword}
                  onChange={handleChange}
                  className={`appearance-none block w-full pl-12 pr-12 py-3 border rounded-xl placeholder-gray-500 focus:outline-none focus:ring-4 focus:ring-[#79DB79]/20 transition-all duration-200 bg-[#0B0C14] text-gray-100 ${
                    formData.confirmPassword && formData.password !== formData.confirmPassword
                      ? 'border-red-500 focus:border-red-500'
                      : formData.confirmPassword && formData.password === formData.confirmPassword
                      ? 'border-[#79DB79] focus:border-[#79DB79]'
                      : 'border-[#1D2027] focus:border-[#79DB79]'
                  }`}
                  placeholder="Confirm your password"
                />
                <button
                  type="button"
                  className="absolute inset-y-0 right-0 pr-4 flex items-center text-gray-400 hover:text-gray-300 transition-colors"
                  onClick={() => setShowConfirmPassword(!showConfirmPassword)}
                >
                  {showConfirmPassword ? (
                    <EyeOff className="h-5 w-5" />
                  ) : (
                    <Eye className="h-5 w-5" />
                  )}
                </button>
              </div>
              
              {/* Password Match Indicator */}
              {formData.confirmPassword && (
                <div className="flex items-center space-x-2 text-xs">
                  {formData.password === formData.confirmPassword ? (
                    <>
                      <CheckCircle className="w-4 h-4 text-[#79DB79]" />
                      <span className="text-[#79DB79] font-medium">Passwords match!</span>
                    </>
                  ) : (
                    <>
                      <div className="w-4 h-4 rounded-full border-2 border-red-500"></div>
                      <span className="text-red-500 font-medium">Passwords do not match</span>
                    </>
                  )}
                </div>
              )}
            </div>

            {/* Submit Button */}
            <div className="pt-4">
              <button
                type="submit"
                disabled={loading || formData.password !== formData.confirmPassword || formData.password.length < 6}
                className="group relative w-full flex justify-center py-3 px-6 border border-transparent text-base font-semibold rounded-xl text-[#0B0C14] bg-[#79DB79] hover:bg-[#6ad26a] focus:outline-none focus:ring-4 focus:ring-[#79DB79]/30 disabled:opacity-50 disabled:cursor-not-allowed transition-all duration-300 shadow-xl hover:shadow-2xl transform hover:scale-[1.01]"
              >
                {loading ? (
                  <div className="flex items-center space-x-2">
                    <div className="animate-spin rounded-full h-5 w-5 border-b-2 border-white"></div>
                    <span>Creating account...</span>
                  </div>
                ) : (
                  <>
                    <span>Create Account</span>
                    <ArrowRight className="ml-2 h-5 w-5 group-hover:translate-x-1 transition-transform duration-200" />
                  </>
                )}
              </button>
            </div>
          </form>

          {/* Sign In Link */}
          <div className="mt-4 text-center">
            <p className="text-gray-400 text-sm">
              Already have an account?{' '}
              <Link to="/login" className="font-semibold text-[#79DB79] hover:text-[#6ad26a] transition-colors hover:underline">
                Sign in here
              </Link>
            </p>
          </div>
        </div>
        {/* Removed feature preview to avoid vertical overflow */}
      </div>
    </div>
  );
};

export default Register;
