import React, { useState, useEffect, useRef } from 'react';
import { Sparkles, Calendar, Download, ArrowLeft, RefreshCw, Layers, Sun, Moon, Maximize2, X, AlertCircle, ChevronLeft, ChevronRight, Loader2 } from 'lucide-react';
import confetti from 'canvas-confetti';
import ImageCard from './ImageCard';
import BrandAssetManager from './BrandAssetManager';

const API_BASE_URL = 'http://localhost:8000';

export default function Dashboard() {
  const [currentTab, setCurrentTab] = useState('campaign-studio'); // campaign-studio, brand-assets
  const [clients, setClients] = useState([]);
  const [selectedClientId, setSelectedClientId] = useState('');
  const [loading, setLoading] = useState(false);
  const [campaignId, setCampaignId] = useState(null);
  const [campaignProgress, setCampaignProgress] = useState(null);
  const [error, setError] = useState(null);
  const [viewState, setViewState] = useState('launchpad'); // launchpad, loading, gallery
  const [selectedMonth, setSelectedMonth] = useState(''); // empty string means all months
  const [offerDetails, setOfferDetails] = useState('');

  // Brand-dealership selector states
  const [brands, setBrands] = useState([]);
  const [selectedBrand, setSelectedBrand] = useState(null);
  const [dealerships, setDealerships] = useState([]);
  const [selectedDealership, setSelectedDealership] = useState(null);
  const [bulkDealership, setBulkDealership] = useState(null);
  const [selectedOverlayId, setSelectedOverlayId] = useState('');
  const [brandsLoading, setBrandsLoading] = useState(false);
  const [dealershipsLoading, setDealershipsLoading] = useState(false);

  // Pre-flight prompt editor states
  const [selectedAspectRatio, setSelectedAspectRatio] = useState('1:1');
  const [preflightTasks, setPreflightTasks] = useState(null);
  const [isPreflighting, setIsPreflighting] = useState(false);
  const [showPreflightPanel, setShowPreflightPanel] = useState(false);

  const [brandPageIndex, setBrandPageIndex] = useState(0);
  const [slideDirection, setSlideDirection] = useState('right');

  const PAGE_SIZE = 3;
  const totalPages = Math.ceil(brands.length / PAGE_SIZE) || 1;
  const currentBrands = brands.slice(brandPageIndex * PAGE_SIZE, (brandPageIndex + 1) * PAGE_SIZE);

  const handlePrevPage = () => {
    if (brandPageIndex > 0) {
      setSlideDirection('left');
      setBrandPageIndex(prev => prev - 1);
    }
  };

  const handleNextPage = () => {
    if (brandPageIndex < totalPages - 1) {
      setSlideDirection('right');
      setBrandPageIndex(prev => prev + 1);
    }
  };

  const handleDotClick = (index) => {
    if (index !== brandPageIndex) {
      setSlideDirection(index > brandPageIndex ? 'right' : 'left');
      setBrandPageIndex(index);
    }
  };

  // Custom premium interactive extensions
  const [theme, setTheme] = useState(() => localStorage.getItem('theme') || 'dark');
  const [activeLightboxImage, setActiveLightboxImage] = useState(null);
  const [lightboxMerging, setLightboxMerging] = useState(false);
  const [currentStatusIndex, setCurrentStatusIndex] = useState(0);

  const statusMessages = [
    "Establishing connection with MySQL server pools...",
    "Retrieving brand configurations and dynamic SVG vectors...",
    "Querying regional showroom dealership listings...",
    "Evaluating regional calendars (Rule A)...",
    "Stitching powertrain matrix items and batch specifications (Rule B)...",
    "Enforcing strict monthly campaign ceilings (Rule C)...",
    "Fetching transparent vehicle model asset canvases (Rule D)...",
    "Formulating custom visual prompt components...",
    "Connecting to OpenAI gpt-image-2 generation worker threads...",
    "Compositing foreground transparency overlays onto high-fidelity backgrounds...",
    "Organizing visual resources in secure local prototypes...",
    "Finalizing image processing and loading assets..."
  ];

  // Sync theme attribute
  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
    localStorage.setItem('theme', theme);
  }, [theme]);

  // Rotate status message during loading
  useEffect(() => {
    if (viewState !== 'loading') {
      setCurrentStatusIndex(0);
      return;
    }
    const interval = setInterval(() => {
      setCurrentStatusIndex(prev => (prev + 1) % statusMessages.length);
    }, 2500);
    return () => clearInterval(interval);
  }, [viewState]);


  // Fetch brands and clients on mount
  useEffect(() => {
    setBrandsLoading(true);
    fetch(`${API_BASE_URL}/api/brands`)
      .then(res => {
        if (!res.ok) throw new Error('Failed to load brands');
        return res.json();
      })
      .then(data => {
        setBrands(data);
        setBrandsLoading(false);
        if (data.length > 0) {
          setSelectedBrand(data[0]);
        }
      })
      .catch(err => {
        console.error(err);
        setError('Could not load brands. Ensure the backend is online.');
        setBrandsLoading(false);
      });

    fetch(`${API_BASE_URL}/clients`)
      .then(res => {
        if (!res.ok) throw new Error('Failed to load clients');
        return res.json();
      })
      .then(data => {
        setClients(data);
      })
      .catch(err => {
        console.error(err);
      });
  }, []);

  // Parse campaign_id from URL query params to load gallery directly
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const urlCampaignId = params.get('campaign_id');
    if (urlCampaignId) {
      setCampaignId(urlCampaignId);
      setViewState('loading');
      setLoading(true);
    }
  }, []);

  // Fetch showrooms when brand selection changes
  useEffect(() => {
    if (!selectedBrand) {
      setDealerships([]);
      setSelectedDealership(null);
      return;
    }
    
    setDealershipsLoading(true);
    setSelectedDealership(null);
    
    fetch(`${API_BASE_URL}/api/dealerships?brand_prefix=${selectedBrand.code_prefix}`)
      .then(res => {
        if (!res.ok) throw new Error('Failed to load dealerships');
        return res.json();
      })
      .then(data => {
        const mappedData = data.map(d => ({
          ...d,
          templateUrl: d.template_image_url,
          templateUrlLight: d.template_url_light,
          templateUrlDark: d.template_url_dark,
          layoutMetadata: d.layout_metadata,
          safeZoneBbox: d.safe_zone_bbox,
          aspectRatio: d.aspect_ratio
        }));
        setDealerships(mappedData);
        setDealershipsLoading(false);
        if (data.length > 0) {
          setSelectedDealership(mappedData[0]);
        }
      })
      .catch(err => {
        console.error(err);
        setError('Could not fetch showrooms for this brand.');
        setDealershipsLoading(false);
      });
  }, [selectedBrand]);

  // Sync client ID, bulk dealership selection, and locked aspect ratio with current selected dealership
  useEffect(() => {
    if (selectedDealership) {
      setSelectedClientId(selectedDealership.code);
      setBulkDealership(selectedDealership);
      if (selectedDealership.aspectRatio) {
        setSelectedAspectRatio(selectedDealership.aspectRatio);
      } else {
        setSelectedAspectRatio('1:1');
      }
    } else {
      setSelectedClientId('');
      setBulkDealership(null);
      setSelectedAspectRatio('1:1');
    }
  }, [selectedDealership]);

  // Polling loop for processing campaigns
  useEffect(() => {
    if (viewState !== 'loading' || !campaignId) return;

    const interval = setInterval(() => {
      fetch(`${API_BASE_URL}/campaign/${campaignId}`)
        .then(res => {
          if (!res.ok) throw new Error('Failed to query campaign status');
          return res.json();
        })
        .then(data => {
          setCampaignProgress(data);
          
          if (data.status === 'completed') {
            clearInterval(interval);
            setViewState('gallery');
            setLoading(false);
            
            // Celebrate campaign delivery!
            try {
              confetti({
                particleCount: 100,
                spread: 70,
                origin: { y: 0.6 }
              });
            } catch (cErr) {
              console.warn(cErr);
            }
          }
        })
        .catch(err => {
          console.error(err);
          setError('Polling error. Check server logs.');
          clearInterval(interval);
        });
    }, 3000);

    return () => clearInterval(interval);
  }, [viewState, campaignId]);

  const handleGenerate = async () => {
    if (!selectedClientId) return;
    setIsPreflighting(true);
    setError(null);
    try {
      const res = await fetch(`${API_BASE_URL}/api/campaign/preview`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ 
          client_id: selectedClientId.toString(), 
          year: 2026,
          month: selectedMonth !== '' ? selectedMonth : null,
          offer_details: offerDetails !== '' ? offerDetails : null
        })
      });

      if (!res.ok) {
        const data = await res.json();
        throw new Error(data.detail || 'Preview generation failed');
      }

      const data = await res.json();
      setPreflightTasks(data.tasks);
      setShowPreflightPanel(true);
    } catch (err) {
      console.error(err);
      setError(err.message);
    } finally {
      setIsPreflighting(false);
    }
  };

  const handleConfirmGenerate = async () => {
    if (!selectedClientId || !preflightTasks) return;
    setLoading(true);
    setError(null);
    setViewState('loading');
    setShowPreflightPanel(false);
    setCampaignProgress({ completed_tasks: 0, total_tasks: 0 });

    try {
      const res = await fetch(`${API_BASE_URL}/generate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ 
          client_id: selectedClientId.toString(), 
          year: 2026,
          month: selectedMonth !== '' ? selectedMonth : null,
          offer_details: offerDetails !== '' ? offerDetails : null,
          custom_tasks: preflightTasks.map(t => ({
            festival_name: t.festival_name,
            model: t.model,
            month: t.month,
            final_prompt: t.final_prompt,
            negative_prompt: t.negative_prompt || ""
          }))
        })
      });

      if (!res.ok) {
        const data = await res.json();
        throw new Error(data.detail || 'Generation failed');
      }

      const data = await res.json();
      setCampaignId(data.campaign_id);
      setCampaignProgress({
        completed_tasks: 0,
        total_tasks: data.total_tasks,
        status: 'processing',
        images: []
      });
    } catch (err) {
      console.error(err);
      setError(err.message);
      setViewState('launchpad');
      setLoading(false);
    }
  };

  const handleReset = () => {
    setCampaignId(null);
    setCampaignProgress(null);
    setViewState('launchpad');
    setError(null);
  };

  const handleDownloadZip = () => {
    if (!campaignId) return;
    const overlayId = selectedOverlayId || (bulkDealership ? bulkDealership._id : '');
    const url = overlayId 
      ? `${API_BASE_URL}/download-zip/${campaignId}?dealership_id=${overlayId}`
      : `${API_BASE_URL}/download-zip/${campaignId}`;
    window.location.href = url;
  };

  // Group images by month for chronological masonry displays
  const getGroupedImages = () => {
    if (!campaignProgress || !campaignProgress.images) return {};
    const grouped = {};
    campaignProgress.images.forEach(img => {
      const month = img.month;
      if (!grouped[month]) grouped[month] = [];
      grouped[month].push(img);
    });
    return grouped;
  };

  const monthNames = [
    "", "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December"
  ];

  const handleInlineBrandConfigChange = (brandId, newConfig) => {
    setBrands(prev => prev.map(b => b._id === brandId ? { ...b, logo_config: newConfig } : b));
    if (selectedBrand && selectedBrand._id === brandId) {
      setSelectedBrand(prev => ({ ...prev, logo_config: newConfig }));
    }
    setDealerships(prev => prev.map(d => {
      if (d.brand_id === brandId) {
        return {
          ...d,
          brand: {
            ...d.brand,
            logoConfig: newConfig
          }
        };
      }
      return d;
    }));
  };

  const handleInlineBrandLogoChange = (brandId, newLogoUrl) => {
    setBrands(prev => prev.map(b => b._id === brandId ? { ...b, logo_url: newLogoUrl } : b));
    if (selectedBrand && selectedBrand._id === brandId) {
      setSelectedBrand(prev => ({ ...prev, logo_url: newLogoUrl }));
    }
    setDealerships(prev => prev.map(d => {
      if (d.brand_id === brandId) {
        return {
          ...d,
          brand: {
            ...d.brand,
            masterLogoUrl: newLogoUrl
          }
        };
      }
      return d;
    }));
  };

  const handleDownloadLightboxBranded = async (e, activeImage) => {
    if (e) e.stopPropagation();
    const image = activeImage.image_url ? `${API_BASE_URL}${activeImage.image_url}` : null;
    if (!image) return;
    setLightboxMerging(true);
    try {
      const absoluteImageUrl = image;
      let response;
      const overlayId = activeImage.selectedOverlayId;
      if (overlayId) {
        const payload = {
          base_image_url: absoluteImageUrl,
          dealership_id: String(overlayId)
        };
        response = await fetch(`${API_BASE_URL}/api/images/merge-on-demand`, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json'
          },
          body: JSON.stringify(payload)
        });
      } else {
        const dealerCode = activeImage.dealershipCode;
        if (!dealerCode) {
          const bulkId = bulkDealership ? bulkDealership._id : null;
          if (bulkId) {
            const payload = {
              base_image_url: absoluteImageUrl,
              dealership_id: String(bulkId)
            };
            response = await fetch(`${API_BASE_URL}/api/images/merge-on-demand`, {
              method: 'POST',
              headers: {
                'Content-Type': 'application/json'
              },
              body: JSON.stringify(payload)
            });
          } else {
            const link = document.createElement('a');
            link.href = absoluteImageUrl;
            link.download = `${activeImage.festival_name || 'image'}.jpg`;
            document.body.appendChild(link);
            link.click();
            document.body.removeChild(link);
            return;
          }
        } else {
          const queryUrl = encodeURIComponent(absoluteImageUrl);
          const queryCode = encodeURIComponent(dealerCode);
          const downloadUrl = `${API_BASE_URL}/api/images/download-branded?generated_image_url=${queryUrl}&dealership_code=${queryCode}`;
          response = await fetch(downloadUrl);
        }
      }

      if (!response.ok) {
        throw new Error(`Server returned ${response.status}`);
      }
      const blob = await response.blob();
      const blobUrl = window.URL.createObjectURL(blob);
      
      const link = document.createElement('a');
      link.href = blobUrl;
      const cleanSubject = (activeImage.model || 'image').toLowerCase().replace(/\s+/g, '_');
      const cleanVariation = (activeImage.festival_name || 'variation').toLowerCase().replace(/\s+/g, '_');
      link.download = `branded_${cleanSubject}_${cleanVariation}.jpg`;
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      window.URL.revokeObjectURL(blobUrl);
    } catch (err) {
      console.error("Error downloading branded banner from lightbox:", err);
      alert("Failed to download branded banner.");
    } finally {
      setLightboxMerging(false);
    }
  };

  const selectedOverlayDealer = (dealerships && selectedOverlayId)
    ? dealerships.find(d => d && (d._id || d.id)?.toString() === selectedOverlayId.toString())
    : null;

  return (
    <div style={{ 
      display: 'flex', 
      flexDirection: 'column', 
      minHeight: '100vh', 
      padding: '40px', 
      maxWidth: '1200px', 
      margin: '0 auto', 
      gap: '32px',
      position: 'relative'
    }}>
      {/* Background ambient glow blobs */}
      <div className="glow-blob blob-1" />
      <div className="glow-blob blob-2" />
      <div className="glow-blob blob-3" />
      {/* Header */}
      <header style={{ 
        display: 'flex', 
        justifyContent: 'space-between', 
        alignItems: 'center', 
        borderBottom: '1px solid hsl(var(--border-color))', 
        paddingBottom: '20px',
        marginBottom: '10px'
      }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
          <div style={{ 
            background: 'linear-gradient(135deg, hsl(var(--primary)), hsl(var(--accent)))', 
            padding: '10px', 
            borderRadius: 'var(--radius-md)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center'
          }}>
            <Layers className="w-5 h-5 text-white" />
          </div>
          <div>
            <h1 style={{ fontSize: '1.25rem', fontWeight: 800, margin: 0, letterSpacing: '-0.02em' }}>IMAGENIX</h1>
            <p style={{ fontSize: '0.65rem', color: 'hsl(var(--text-secondary))', fontFamily: 'monospace', margin: 0 }}>
              2026 Event-Driven Engine v1.0
            </p>
          </div>
        </div>
        

        
        <div style={{ display: 'flex', alignItems: 'center', gap: '16px' }}>
          <button
            onClick={() => setTheme(prev => prev === 'dark' ? 'light' : 'dark')}
            className="btn-icon"
            style={{ 
              borderRadius: 'var(--radius-sm)', 
              display: 'flex', 
              alignItems: 'center', 
              justifyContent: 'center',
              width: '38px',
              height: '38px',
              cursor: 'pointer'
            }}
            title={`Switch to ${theme === 'dark' ? 'Light' : 'Dark'} Mode`}
          >
            {theme === 'dark' ? <Sun className="w-4 h-4 text-amber-400" /> : <Moon className="w-4 h-4 text-indigo-600" />}
          </button>

          {viewState === 'gallery' && (
            <button 
              onClick={handleReset}
              className="btn btn-secondary"
              style={{ fontSize: '0.8rem', padding: '8px 16px', borderRadius: 'var(--radius-sm)' }}
            >
              <ArrowLeft className="w-4 h-4" /> Start New Campaign
            </button>
          )}
        </div>
      </header>

      {/* Error alert Banner */}
      {error && (
        <div className="alert-banner alert-banner-error" style={{ margin: '0 auto', maxWidth: '600px', width: '100%' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', width: '100%', alignItems: 'center' }}>
            <span>{error}</span>
            <button onClick={() => setError(null)} style={{ background: 'none', border: 'none', color: 'inherit', cursor: 'pointer', fontSize: '1.2rem', fontWeight: 'bold' }}>×</button>
          </div>
        </div>
      )}

      {/* Main UI Area */}
      <main style={{ flex: '1', display: 'flex', flexDirection: 'column', justifyContent: 'center' }}>
        
        <>
            {/* STATE 1: LAUNCHPAD */}
            {currentTab === 'campaign-studio' && viewState === 'launchpad' && (
          <div className="console-grid animate-fade-in-up">
            
            {/* LEFT COLUMN: INTERACTIVE FORM */}
            <div className="glass-panel" style={{
              padding: '36px',
              display: 'flex',
              flexDirection: 'column',
              gap: '24px',
              boxShadow: 'var(--shadow-lg)',
              borderTop: '2.5px solid hsl(var(--primary))'
            }}>
              <div style={{ marginBottom: '8px' }}>
                <span className="header-badge" style={{ marginBottom: '12px' }}>
                  <Sparkles className="w-3.5 h-3.5 animate-pulse" /> Rules Engine Active
                </span>
                <h2 className="title-gradient" style={{ fontSize: '1.8rem', fontWeight: 800, margin: '8px 0 0 0' }}>
                  Promotional Campaign
                </h2>
                <p style={{ fontSize: '0.8rem', color: 'hsl(var(--text-secondary))', marginTop: '8px', lineHeight: '1.4' }}>
                  Generate an entire year's worth of regional and powertrain promotional images with a single click.
                </p>
              </div>

              {/* Step 1: Brand Picker */}
              <div className="form-group flex flex-col gap-2">
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                    <label className="form-label" style={{ margin: 0 }}>Select Automotive Brand</label>
                    {selectedBrand && (
                      <span className="header-badge" style={{ fontSize: '0.6rem', padding: '1px 6px', margin: 0, background: 'hsl(var(--primary) / 0.15)', color: 'hsl(var(--primary))' }}>
                        1 Selected
                      </span>
                    )}
                  </div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                    <span style={{ fontFamily: 'monospace', fontSize: '0.75rem', color: 'hsl(var(--text-secondary))', marginRight: '4px' }}>
                      {brandPageIndex + 1} / {totalPages}
                    </span>
                    <button
                      type="button"
                      onClick={handlePrevPage}
                      disabled={brandPageIndex === 0}
                      className="btn-icon"
                      style={{ padding: '4px', display: 'flex', alignItems: 'center', justifyContent: 'center', cursor: brandPageIndex === 0 ? 'not-allowed' : 'pointer', opacity: brandPageIndex === 0 ? 0.3 : 1 }}
                      title="Previous Page"
                    >
                      <ChevronLeft className="w-4 h-4" />
                    </button>
                    <button
                      type="button"
                      onClick={handleNextPage}
                      disabled={brandPageIndex === totalPages - 1}
                      className="btn-icon"
                      style={{ padding: '4px', display: 'flex', alignItems: 'center', justifyContent: 'center', cursor: brandPageIndex === totalPages - 1 ? 'not-allowed' : 'pointer', opacity: brandPageIndex === totalPages - 1 ? 0.3 : 1 }}
                      title="Next Page"
                    >
                      <ChevronRight className="w-4 h-4" />
                    </button>
                  </div>
                </div>
                {brandsLoading ? (
                  <div className="flex items-center gap-2 text-sm text-[hsl(var(--text-secondary))] p-3 bg-white/5 rounded-lg border border-white/10 animate-pulse">
                    <RefreshCw className="w-4 h-4 animate-spin text-[hsl(var(--primary))]" />
                    Loading brands...
                  </div>
                ) : (
                  <>
                    <div key={brandPageIndex} className={`brand-grid slide-${slideDirection}`}>
                      {currentBrands.map((b, idx) => {
                        const isSelected = selectedBrand && (selectedBrand._id || selectedBrand.id) === (b._id || b.id);
                        return (
                          <button
                            key={b._id || b.id || idx}
                            type="button"
                            onClick={() => setSelectedBrand(b)}
                            className={`brand-btn ${isSelected ? 'active' : ''}`}
                          >
                            {b.logo_url ? (
                              <img
                                src={b.logo_url.startsWith('http') ? b.logo_url : `${API_BASE_URL}${b.logo_url}`}
                                alt={b.name}
                                className="brand-logo-img"
                                onError={(e) => {
                                  e.target.style.display = 'none';
                                  e.target.nextSibling.style.display = 'block';
                                }}
                              />
                            ) : (
                              <span className="brand-text-fallback">{b.name}</span>
                            )}
                            
                            {/* Fallback label when image error triggers display:block */}
                            {b.logo_url && (
                              <span className="brand-text-fallback" style={{ display: 'none' }}>
                                {b.name}
                              </span>
                            )}
                            
                            <span className="brand-code-sub">{b.code_prefix}</span>
                          </button>
                        );
                      })}
                    </div>
                    
                    {/* Page dot indicators */}
                    <div className="brand-dots">
                      {Array.from({ length: totalPages }).map((_, idx) => (
                        <button
                          key={idx}
                          type="button"
                          onClick={() => handleDotClick(idx)}
                          className={`brand-dot ${idx === brandPageIndex ? 'active' : ''}`}
                          title={`Page ${idx + 1}`}
                        />
                      ))}
                    </div>
                  </>
                )}
              </div>

              {/* Step 3: Cascading Dealership Filter */}
              <div className="form-group flex flex-col gap-2">
                <label className="form-label">Select Dealership Location</label>
                {dealershipsLoading ? (
                  <div className="flex items-center gap-2 text-sm text-[hsl(var(--text-secondary))] p-3 bg-white/5 rounded-lg border border-white/10 animate-pulse">
                    <RefreshCw className="w-4 h-4 animate-spin text-[hsl(var(--primary))]" />
                    Loading showrooms...
                  </div>
                ) : dealerships.length > 0 ? (
                  <select
                    value={selectedDealership ? selectedDealership._id : ''}
                    onChange={(e) => {
                      const d = dealerships.find(item => item && (item._id || item.id)?.toString() === e.target.value?.toString());
                      setSelectedDealership(d);
                    }}
                    className="form-control w-full bg-[hsl(var(--bg-tertiary))] text-[hsl(var(--text-primary))] border border-[hsl(var(--border-color))] p-3 rounded-lg focus:border-[hsl(var(--primary))] outline-none text-sm"
                  >
                    {dealerships.map(d => (
                      <option key={d._id} value={d._id}>
                        {d.name} ({d.location})
                      </option>
                    ))}
                  </select>
                ) : (
                  <div className="text-xs text-[hsl(var(--error))] p-3 bg-[hsl(var(--error))/0.1] rounded-lg border border-[hsl(var(--error))/0.2]">
                    No active showrooms found for this brand.
                  </div>
                )}
              </div>

              <div className="form-group">
                <label className="form-label" style={{ marginBottom: '8px' }}>Select Month (Optional)</label>
                <select
                  value={selectedMonth}
                  onChange={(e) => setSelectedMonth(e.target.value)}
                  className="form-control"
                >
                  <option value="">All Months</option>
                  <option value="January">January</option>
                  <option value="February">February</option>
                  <option value="March">March</option>
                  <option value="April">April</option>
                  <option value="May">May</option>
                  <option value="June">June</option>
                  <option value="July">July</option>
                  <option value="August">August</option>
                  <option value="September">September</option>
                  <option value="October">October</option>
                  <option value="November">November</option>
                  <option value="December">December</option>
                </select>
              </div>

              <div className="form-group">
                <label className="form-label" style={{ marginBottom: '8px' }}>Offer Details (Optional)</label>
                <input
                  type="text"
                  placeholder="e.g., Save up to ₹50,000 or 0% APR"
                  value={offerDetails}
                  onChange={(e) => setOfferDetails(e.target.value)}
                  className="form-control"
                />
              </div>

              <div className="form-group">
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '8px' }}>
                  <label className="form-label" style={{ margin: 0 }}>Aspect Ratio</label>
                  {selectedDealership?.aspectRatio && (
                    <span className="header-badge" style={{ fontSize: '0.6rem', padding: '2px 6px', margin: 0, background: 'hsl(var(--primary) / 0.15)', color: 'hsl(var(--primary))' }}>
                      🔒 Locked to Template
                    </span>
                  )}
                </div>
                <select
                  value={selectedAspectRatio}
                  onChange={(e) => setSelectedAspectRatio(e.target.value)}
                  disabled={!!selectedDealership?.aspectRatio}
                  className="form-control"
                  style={{
                    opacity: selectedDealership?.aspectRatio ? 0.7 : 1,
                    cursor: selectedDealership?.aspectRatio ? 'not-allowed' : 'pointer'
                  }}
                >
                  <option value="1:1">1:1 Square (e.g. Instagram Feed)</option>
                  <option value="4:5">4:5 Portrait (e.g. Facebook/Instagram Portrait)</option>
                  <option value="16:9">16:9 Landscape (e.g. YouTube/Web Banner)</option>
                  <option value="9:16">9:16 Stories (e.g. TikTok/Reels)</option>
                </select>
              </div>

              <button
                onClick={handleGenerate}
                disabled={loading || isPreflighting || !selectedClientId}
                className="btn btn-primary"
                style={{ width: '100%', padding: '14px 20px', gap: '10px', fontSize: '1rem' }}
              >
                {isPreflighting && <RefreshCw className="w-4 h-4 animate-spin" />}
                Trigger Full Campaign Automation
              </button>
            </div>
            
            {/* RIGHT COLUMN: LIVE CONSOLE PREVIEW */}
            <div className="glass-panel flex flex-col gap-6" style={{
              padding: '36px',
              boxShadow: 'var(--shadow-lg)',
              borderTop: '2.5px solid hsl(var(--secondary))',
              minHeight: '100%'
            }}>
              <div>
                <h3 className="title-gradient" style={{ fontSize: '1.4rem', fontWeight: 800, margin: 0 }}>
                  Campaign Live Console
                </h3>
                <p style={{ fontSize: '0.78rem', color: 'hsl(var(--text-secondary))', marginTop: '4px' }}>
                  Real-time variables parsed by the orchestration engine.
                </p>
              </div>
              
              {selectedBrand ? (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
                  {/* Dynamic Logo Card */}
                  <div style={{ display: 'flex', alignItems: 'center', gap: '16px', padding: '16px', background: 'rgba(255,255,255,0.03)', borderRadius: 'var(--radius-md)', border: '1px solid rgba(255,255,255,0.06)' }}>
                    {selectedBrand.logo_url ? (
                      <img
                        src={selectedBrand.logo_url.startsWith('http') ? selectedBrand.logo_url : `${API_BASE_URL}${selectedBrand.logo_url}`}
                        alt={`${selectedBrand.name} Logo`}
                        style={{ height: '48px', width: '48px', objectFit: 'contain', background: 'rgba(255,255,255,0.05)', padding: '4px', borderRadius: 'var(--radius-sm)' }}
                        onError={(e) => {
                          e.target.style.display = 'none';
                          e.target.nextSibling.style.display = 'flex';
                        }}
                      />
                    ) : null}
                    <div 
                      className="hidden items-center justify-center bg-[hsl(var(--primary))] text-white font-extrabold rounded-lg text-xs uppercase tracking-widest"
                      style={{ display: !selectedBrand.logo_url ? 'flex' : 'none', height: '48px', width: '48px' }}
                    >
                      {selectedBrand.name.substring(0, 2)}
                    </div>
                    <div style={{ display: 'flex', flexDirection: 'column' }}>
                      <span style={{ fontWeight: 700, fontSize: '1rem', color: '#fff' }}>{selectedBrand.name}</span>
                      <span style={{ fontSize: '0.65rem', color: 'hsl(var(--text-secondary))', fontFamily: 'monospace', textTransform: 'uppercase', marginTop: '2px' }}>PREFIX: {selectedBrand.code_prefix}</span>
                    </div>
                  </div>

                  {/* Active Models Card */}
                  {selectedClientId && clients.length > 0 && (
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', padding: '16px', background: 'rgba(255,255,255,0.03)', borderRadius: 'var(--radius-md)', border: '1px solid rgba(255,255,255,0.06)' }}>
                      <span style={{ fontSize: '0.65rem', color: 'hsl(var(--text-secondary))', fontWeight: 800, textTransform: 'uppercase', letterSpacing: '0.05em' }}>Catalog Specifications</span>
                      
                      <div style={{ display: 'flex', flexDirection: 'column', gap: '12px', marginTop: '4px' }}>
                        <div>
                          <span style={{ fontSize: '0.7rem', color: 'hsl(var(--text-muted))', display: 'block', marginBottom: '6px' }}>Available Models</span>
                          <div className="model-pill-grid">
                            {clients.find(c => c && ((c._id || c.id)?.toString() === selectedClientId?.toString() || c.code === selectedClientId))?.active_models.map(m => (
                              <span key={m} className="model-pill">{m}</span>
                            ))}
                          </div>
                        </div>

                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', paddingTop: '8px', borderTop: '1px solid rgba(255,255,255,0.05)' }}>
                          <span style={{ fontSize: '0.7rem', color: 'hsl(var(--text-muted))' }}>Supported Powertrains</span>
                          <span style={{ fontSize: '0.7rem', fontWeight: 700, color: '#fff', background: 'rgba(255,255,255,0.05)', padding: '2px 8px', borderRadius: 'var(--radius-full)' }}>
                            {clients.find(c => c && ((c._id || c.id)?.toString() === selectedClientId?.toString() || c.code === selectedClientId))?.powertrains.join(' / ')}
                          </span>
                        </div>
                      </div>
                    </div>
                  )}

                  {/* Selected Showroom Card */}
                  {selectedDealership ? (
                    <div className="showroom-spec-card">
                      <div className="showroom-spec-header">
                        <span className="showroom-spec-title">Active Showroom Specs</span>
                        <span className="showroom-status-badge">
                          {selectedDealership.status}
                        </span>
                      </div>
                      
                      <div className="showroom-spec-grid">
                        <div className="showroom-spec-field full-width">
                          <span className="showroom-spec-label">Showroom Name</span>
                          <span className="showroom-spec-value">{selectedDealership.name}</span>
                        </div>
                        <div className="showroom-spec-field">
                          <span className="showroom-spec-label">Showroom Code</span>
                          <span className="showroom-spec-code">{selectedDealership.code}</span>
                        </div>
                        <div className="showroom-spec-field">
                          <span className="showroom-spec-label">Location</span>
                          <span className="showroom-spec-value">{selectedDealership.location}</span>
                        </div>
                        <div className="showroom-spec-field full-width">
                          <span className="showroom-spec-label">Address</span>
                          <span className="showroom-spec-value">{selectedDealership.address || 'N/A'}</span>
                        </div>
                        <div className="showroom-spec-field">
                          <span className="showroom-spec-label">Phone</span>
                          <span className="showroom-spec-value">{selectedDealership.phone || 'N/A'}</span>
                        </div>
                        <div className="showroom-spec-field">
                          <span className="showroom-spec-label">Email</span>
                          <span className="showroom-spec-value">{selectedDealership.contact_email || 'N/A'}</span>
                        </div>
                      </div>
                    </div>
                  ) : (
                    <div style={{ padding: '16px', background: 'rgba(234,179,8,0.05)', border: '1px solid rgba(234,179,8,0.1)', color: '#fbbf24', borderRadius: 'var(--radius-md)', fontSize: '0.75rem' }}>
                      Please select a dealership location to complete configuration.
                    </div>
                  )}

                  {/* Terminal block for Prompt Preview */}
                  <div className="terminal-block">
                    <div className="terminal-header">
                      <span className="terminal-dot" style={{ backgroundColor: '#ef4444' }} />
                      <span className="terminal-dot" style={{ backgroundColor: '#f59e0b' }} />
                      <span className="terminal-dot" style={{ backgroundColor: '#10b981' }} />
                      <span style={{ fontSize: '9px', color: 'hsl(var(--text-muted))', fontFamily: 'monospace', marginLeft: '8px' }}>PROMPT_GENERATOR_SYSTEM.SH</span>
                    </div>
                    <div style={{ fontFamily: 'monospace', fontSize: '10px', lineHeight: '1.6', color: 'rgba(255,255,255,0.9)' }}>
                      <div>$ env --parse-inputs</div>
                      <div style={{ color: 'hsl(var(--secondary))' }}>&gt; Brand: {selectedBrand.name}</div>
                      <div style={{ color: 'hsl(var(--secondary))' }}>&gt; Showroom: {selectedDealership?.name || 'Pending'}</div>
                      <div style={{ color: 'hsl(var(--secondary))' }}>&gt; Month Filter: {selectedMonth || 'All'}</div>
                      <div style={{ color: 'hsl(var(--secondary))' }}>&gt; Offer: {offerDetails || 'Default Campaign'}</div>
                      <div style={{ color: '#10b981', marginTop: '8px' }}>&gt; Status: Ready to execute rules engine...</div>
                    </div>
                  </div>
                </div>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', padding: '48px 0', textAlign: 'center', color: 'hsl(var(--text-muted))' }}>
                  <Sparkles className="w-8 h-8 mb-3 animate-pulse" style={{ opacity: 0.4 }} />
                  <p style={{ fontSize: '0.75rem' }}>Select a brand to view the campaign configuration metrics.</p>
                </div>
              )}
            </div>
          </div>
        ) }

        {/* STATE 2: LOADING PROGRESS STATE */}
        {currentTab === 'campaign-studio' && viewState === 'loading' && campaignProgress && (
          <div className="glass-panel animate-fade-in-up" style={{
            maxWidth: '500px',
            width: '100%',
            margin: '20px auto 0 auto',
            padding: '40px',
            textAlign: 'center',
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            gap: '24px'
          }}>
            {/* Spinning loader ring */}
            <div style={{
              position: 'relative',
              width: '90px',
              height: '90px',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center'
            }}>
              <div style={{
                position: 'absolute',
                width: '100%',
                height: '100%',
                borderRadius: '50%',
                border: '4px solid hsl(var(--border-color))',
                borderTopColor: 'hsl(var(--primary))',
                animation: 'spin-slow 2s linear infinite'
              }} />
              <span style={{ fontSize: '1.2rem', fontWeight: 800, fontFamily: 'monospace' }}>
                {campaignProgress.total_tasks > 0 
                  ? Math.round((campaignProgress.completed_tasks / campaignProgress.total_tasks) * 100) 
                  : 0}%
              </span>
            </div>

            <div>
              <h3 style={{ fontSize: '1.2rem', fontWeight: 700, margin: 0 }}>
                Processing: {campaignProgress.completed_tasks} of {campaignProgress.total_tasks} Total Images Generated
              </h3>
              <p style={{ fontSize: '0.8rem', color: 'hsl(var(--secondary))', fontFamily: 'monospace', marginTop: '8px', minHeight: '24px', transition: 'all 0.5s ease' }} className="animate-pulse">
                &gt; {statusMessages[currentStatusIndex]}
              </p>
            </div>

            <div style={{
              background: 'hsl(var(--bg-tertiary) / 0.4)',
              border: '1px solid hsl(var(--border-color))',
              borderRadius: 'var(--radius-md)',
              padding: '16px',
              width: '100%',
              fontSize: '0.8rem',
              display: 'flex',
              flexDirection: 'column',
              gap: '6px'
            }}>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <span style={{ color: 'hsl(var(--text-secondary))' }}>Total Planned Campaign:</span>
                <span style={{ fontWeight: 600 }}>{campaignProgress.total_tasks} Images</span>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <span style={{ color: 'hsl(var(--text-secondary))' }}>Generated Visuals:</span>
                <span style={{ fontWeight: 800, color: 'hsl(var(--secondary))' }}>
                  {campaignProgress.completed_tasks} / {campaignProgress.total_tasks}
                </span>
              </div>
              <div style={{
                width: '100%',
                backgroundColor: 'hsl(var(--bg-primary))',
                height: '6px',
                borderRadius: 'var(--radius-full)',
                marginTop: '10px',
                overflow: 'hidden',
                border: '1px solid hsl(var(--border-color))'
              }}>
                <div style={{
                  height: '100%',
                  background: 'linear-gradient(90deg, hsl(var(--primary)), hsl(var(--secondary)))',
                  borderRadius: 'var(--radius-full)',
                  width: `${campaignProgress.total_tasks > 0 ? (campaignProgress.completed_tasks / campaignProgress.total_tasks) * 100 : 0}%`,
                  transition: 'width var(--transition-normal)'
                }} />
              </div>
            </div>
          </div>
        )}

        {/* STATE 3: DELIVERY GALLERY */}
        {currentTab === 'campaign-studio' && viewState === 'gallery' && campaignProgress && (
          <div className="animate-fade-in-up" style={{ width: '100%', display: 'flex', flexDirection: 'column', gap: '32px' }}>
            
            {/* Top Action Panel */}
            <div className="glass-panel" style={{
              padding: '24px 32px',
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              flexWrap: 'wrap',
              gap: '20px'
            }}>
              <div>
                <span className="header-badge" style={{ background: 'hsl(var(--success) / 0.1)', borderColor: 'hsl(var(--success) / 0.3)', color: 'hsl(var(--success))' }}>
                  Campaign Generation Complete
                </span>
                <h3 style={{ fontSize: '1.4rem', fontWeight: 800, marginTop: '8px', margin: '8px 0 0 0' }}>
                  {campaignProgress.client_name} &bull; 2026 Visual Suite
                </h3>
                <p style={{ fontSize: '0.8rem', color: 'hsl(var(--text-secondary))', marginTop: '4px', margin: '4px 0 0 0' }}>
                  Driven dynamically by the Content Calendar database.
                </p>
              </div>

              {/* Bulk Dealership Overlay Dropdown */}
              <div style={{ display: 'flex', alignItems: 'center', gap: '20px', flexWrap: 'wrap' }}>
                <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
                  <label style={{ fontSize: '0.65rem', color: 'hsl(var(--text-secondary))', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.05em' }}>
                    Bulk Dealership Overlay
                  </label>
                  <select
                    value={bulkDealership ? bulkDealership._id : ''}
                    onChange={(e) => {
                      const d = dealerships.find(item => item && (item._id || item.id)?.toString() === e.target.value?.toString());
                      setBulkDealership(d);
                    }}
                    className="form-control"
                    style={{ padding: '8px 16px', fontSize: '0.85rem', minWidth: '220px', borderRadius: 'var(--radius-sm)' }}
                  >
                    <option value="">-- No Overlay / Default --</option>
                    {dealerships.map(d => (
                      <option key={d._id} value={d._id}>
                        {d.name} ({d.location})
                      </option>
                    ))}
                  </select>
                </div>

                <button
                  onClick={handleDownloadZip}
                  className="btn btn-primary"
                  style={{ 
                    background: 'linear-gradient(135deg, hsl(var(--success)), #10b981)',
                    boxShadow: '0 4px 15px hsl(var(--success) / 0.2)',
                    fontSize: '0.85rem',
                    padding: '12px 24px',
                    borderRadius: 'var(--radius-sm)',
                    marginTop: '16px'
                  }}
                >
                  <Download className="w-4.5 h-4.5" /> Download Entire Campaign (.ZIP)
                </button>
              </div>
            </div>

            {/* Content Calendar Breakdown Card */}
            {(() => {
              const aggregation = {};
              (campaignProgress.images || []).forEach(img => {
                const event = img.festival_name || "General Campaign";
                const ctype = img.content_type_name || "Sales Poster";
                const isCompleted = img.status === "Completed";
                
                if (!aggregation[event]) {
                  aggregation[event] = {
                    event_name: event,
                    total: 0,
                    completed: 0,
                    types: {}
                  };
                }
                
                aggregation[event].total += 1;
                if (isCompleted) {
                  aggregation[event].completed += 1;
                }
                
                if (!aggregation[event].types[ctype]) {
                  aggregation[event].types[ctype] = {
                    total: 0,
                    completed: 0
                  };
                }
                aggregation[event].types[ctype].total += 1;
                if (isCompleted) {
                  aggregation[event].types[ctype].completed += 1;
                }
              });

              return (
                <div className="glass-panel" style={{ padding: '24px 32px', borderLeft: '4px solid hsl(var(--secondary))' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '16px' }}>
                    <Calendar className="w-5 h-5 text-[hsl(var(--primary))]" />
                    <h4 style={{ fontSize: '1.1rem', fontWeight: 800, margin: 0 }}>Content Calendar Breakdown</h4>
                  </div>
                  
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
                    {Object.values(aggregation).map(agg => (
                      <div 
                        key={agg.event_name} 
                        style={{ 
                          background: 'rgba(255,255,255,0.02)', 
                          border: '1px solid hsl(var(--border-color))', 
                          borderRadius: 'var(--radius-md)',
                          padding: '16px',
                          display: 'flex',
                          flexDirection: 'column',
                          gap: '12px'
                        }}
                      >
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '8px' }}>
                          <span style={{ fontWeight: 800, fontSize: '0.95rem', color: '#fff' }}>{agg.event_name}</span>
                          <span style={{ fontSize: '0.8rem', fontWeight: 700, color: 'hsl(var(--secondary))', background: 'rgba(255,255,255,0.05)', padding: '2px 8px', borderRadius: 'var(--radius-sm)' }}>
                            Total Campaign Images: {agg.total} (Completed: {agg.completed}/{agg.total})
                          </span>
                        </div>
                        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(200px, 1fr))', gap: '12px' }}>
                          {Object.entries(agg.types).map(([type, counts]) => (
                            <div 
                              key={type} 
                              style={{ 
                                background: 'rgba(0,0,0,0.15)', 
                                border: '1px solid rgba(255,255,255,0.04)', 
                                borderRadius: 'var(--radius-sm)', 
                                padding: '10px 14px',
                                display: 'flex',
                                justifyContent: 'space-between',
                                alignItems: 'center'
                              }}
                            >
                              <span style={{ fontSize: '0.75rem', color: 'hsl(var(--text-secondary))' }}>{type}</span>
                              <span style={{ 
                                fontSize: '0.75rem', 
                                fontWeight: 700, 
                                color: counts.completed === counts.total ? 'hsl(var(--success))' : 'hsl(var(--text-secondary))'
                              }}>
                                {counts.completed}/{counts.total} completed
                              </span>
                            </div>
                          ))}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              );
            })()}

            {/* Overlay Selector Control Bar */}
            <div className="glass-panel flex flex-col gap-5 animate-fade-in-up" style={{ padding: '24px 32px' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '16px', flexWrap: 'wrap' }}>
                <label style={{ fontSize: '0.85rem', fontWeight: 700, color: 'hsl(var(--text-primary))' }}>
                  Preview Branding Overlay:
                </label>
                <select
                  value={selectedOverlayId}
                  onChange={(e) => setSelectedOverlayId(e.target.value)}
                  className="form-control"
                  style={{ padding: '8px 16px', fontSize: '0.85rem', minWidth: '240px', borderRadius: 'var(--radius-sm)' }}
                >
                  <option value="">-- No Overlay (Raw AI) --</option>
                  {dealerships.map(d => (
                    <option key={d._id} value={d._id}>
                      {d.name} ({d.location})
                    </option>
                  ))}
                </select>
              </div>

              {selectedOverlayDealer && (
                <div style={{ borderTop: '1px solid rgba(255,255,255,0.06)', paddingTop: '20px' }}>
                  <BrandAssetManager
                    activeBrandId={selectedOverlayDealer.brand_id || selectedOverlayDealer.brand?._id}
                    inline={true}
                    onConfigChange={(newConfig) => handleInlineBrandConfigChange(selectedOverlayDealer.brand_id, newConfig)}
                    onLogoUrlChange={(newLogoUrl) => handleInlineBrandLogoChange(selectedOverlayDealer.brand_id, newLogoUrl)}
                  />
                </div>
              )}
            </div>

            {/* Masonry image items grouped by Month */}
            <div style={{ display: 'flex', flexDirection: 'column', gap: '48px' }}>
              {Object.keys(getGroupedImages()).sort((a, b) => {
                const monthOrder = {
                  "January": 1, "February": 2, "March": 3, "April": 4, "May": 5, "June": 6,
                  "July": 7, "August": 8, "September": 9, "October": 10, "November": 11, "December": 12
                };
                return (monthOrder[a] || 0) - (monthOrder[b] || 0);
              }).map(month => (
                <div key={month} style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
                  <div style={{ 
                    display: 'flex', 
                    alignItems: 'center', 
                    gap: '12px', 
                    borderBottom: '1px solid hsl(var(--border-color))',
                    paddingBottom: '8px'
                  }}>
                    <Calendar className="w-4.5 h-4.5 text-purple-400" />
                    <h4 style={{ fontSize: '1rem', fontWeight: 800, textTransform: 'uppercase', letterSpacing: '0.05em', margin: 0 }}>
                      {month}
                    </h4>
                    <span style={{
                      fontSize: '0.7rem',
                      background: 'hsl(var(--bg-tertiary))',
                      color: 'hsl(var(--text-secondary))',
                      padding: '2px 8px',
                      borderRadius: 'var(--radius-sm)',
                      fontWeight: 600
                    }}>
                      {getGroupedImages()[month].length} Visuals
                    </span>
                  </div>
                  {(() => {
                    const monthImages = getGroupedImages()[month] || [];
                    const groupedByFestival = {};
                    monthImages.forEach(img => {
                      const festivalName = img.festival_name || "General Campaign";
                      if (!groupedByFestival[festivalName]) {
                        groupedByFestival[festivalName] = [];
                      }
                      groupedByFestival[festivalName].push(img);
                    });
                    
                    return Object.keys(groupedByFestival).map(festivalName => {
                      const festivalImages = groupedByFestival[festivalName];
                      return (
                        <div key={festivalName} style={{ display: 'flex', flexDirection: 'column', gap: '16px', marginTop: '12px' }}>
                          <div style={{
                            display: 'flex',
                            alignItems: 'center',
                            gap: '10px',
                            padding: '8px 16px',
                            background: 'rgba(255, 255, 255, 0.02)',
                            borderRadius: 'var(--radius-sm)',
                            borderLeft: '4px solid hsl(var(--primary))'
                          }}>
                            <h5 style={{ fontSize: '0.85rem', fontWeight: 800, margin: 0, color: 'hsl(var(--text-primary))' }}>
                              {festivalName} Campaign
                            </h5>
                            <span style={{
                              fontSize: '0.65rem',
                              background: 'hsl(var(--bg-tertiary))',
                              color: 'hsl(var(--text-secondary))',
                              padding: '2px 8px',
                              borderRadius: 'var(--radius-sm)',
                              fontWeight: 600
                            }}>
                              {festivalImages.length} Visuals
                            </span>
                          </div>
                          
                          <div className="results-grid">
                            {festivalImages.map((img, idx) => {
                              const selectedOverlayDealer = (dealerships && selectedOverlayId)
                                ? dealerships.find(d => d && (d._id || d.id)?.toString() === selectedOverlayId.toString())
                                : null;
                              const overlayTemplateUrl = selectedOverlayDealer ? selectedOverlayDealer.templateUrl : null;
                              const overlayTemplateUrlLight = selectedOverlayDealer ? selectedOverlayDealer.templateUrlLight : null;
                              const overlayTemplateUrlDark = selectedOverlayDealer ? selectedOverlayDealer.templateUrlDark : null;
                              const overlayLayoutMetadata = selectedOverlayDealer ? selectedOverlayDealer.layoutMetadata : null;
                              const overlaySafeZoneBbox = selectedOverlayDealer ? selectedOverlayDealer.safeZoneBbox : null;
                              const overlayDealershipCode = selectedOverlayDealer ? selectedOverlayDealer.code : '';
                              return (
                                <ImageCard
                                  key={img.id || idx}
                                  index={idx}
                                  image={img.image_url ? `${API_BASE_URL}${img.image_url}` : null}
                                  prompt={img.final_prompt || img.prompt}
                                  subject={img.model}
                                  variation={img.festival_name}
                                  status="Completed"
                                  error=""
                                  provider=""
                                  initialDealershipText={selectedOverlayDealer ? selectedOverlayDealer.name : (bulkDealership ? bulkDealership.name : 'Authorized Dealership')}
                                  initialAddressText={selectedOverlayDealer ? (selectedOverlayDealer.address || selectedOverlayDealer.location) : (bulkDealership ? (bulkDealership.address || bulkDealership.location) : 'Premium Sales & Service')}
                                  initialContactText={selectedOverlayDealer ? (selectedOverlayDealer.phone || selectedOverlayDealer.contact_email) : (bulkDealership ? (bulkDealership.phone || bulkDealership.contact_email) : '')}
                                  templateImageUrl={selectedOverlayId ? overlayTemplateUrl : (bulkDealership ? (bulkDealership.templateUrl || bulkDealership.template_image_url) : null)}
                                  templateUrlLight={selectedOverlayId ? overlayTemplateUrlLight : (bulkDealership ? bulkDealership.templateUrlLight : null)}
                                  templateUrlDark={selectedOverlayId ? overlayTemplateUrlDark : (bulkDealership ? bulkDealership.templateUrlDark : null)}
                                  layoutMetadata={selectedOverlayId ? overlayLayoutMetadata : (bulkDealership ? bulkDealership.layoutMetadata : null)}
                                  safeZoneBbox={selectedOverlayId ? overlaySafeZoneBbox : (bulkDealership ? bulkDealership.safeZoneBbox : null)}
                                  dealershipCode={selectedOverlayId ? overlayDealershipCode : (bulkDealership ? bulkDealership.code : '')}
                                  selectedOverlayId={selectedOverlayId}
                                  aspectRatio={selectedOverlayId ? (selectedOverlayDealer ? selectedOverlayDealer.aspectRatio : null) : (bulkDealership ? bulkDealership.aspectRatio : null)}
                                  brand={selectedOverlayDealer ? selectedOverlayDealer.brand : (bulkDealership ? bulkDealership.brand : (selectedBrand ? { name: selectedBrand.name, masterLogoUrl: selectedBrand.logo_url, logoConfig: selectedBrand.logo_config } : null))}
                                  footerUrl={selectedOverlayDealer ? selectedOverlayDealer.footerUrl : (bulkDealership ? bulkDealership.footerUrl : (selectedDealership ? selectedDealership.footerUrl : null))}
                                  onPreview={(resolvedTpl) => {
                                    setActiveLightboxImage({
                                      ...img,
                                      resolvedTemplateUrl: resolvedTpl,
                                      brand: selectedOverlayDealer ? selectedOverlayDealer.brand : (bulkDealership ? bulkDealership.brand : (selectedBrand ? { name: selectedBrand.name, masterLogoUrl: selectedBrand.logo_url, logoConfig: selectedBrand.logo_config } : null)),
                                      footerUrl: selectedOverlayDealer ? selectedOverlayDealer.footerUrl : (bulkDealership ? bulkDealership.footerUrl : (selectedDealership ? selectedDealership.footerUrl : null)),
                                      templateImageUrl: selectedOverlayId ? overlayTemplateUrl : (bulkDealership ? (bulkDealership.templateUrl || bulkDealership.template_image_url) : null),
                                      templateUrlLight: selectedOverlayId ? overlayTemplateUrlLight : (bulkDealership ? bulkDealership.templateUrlLight : null),
                                      templateUrlDark: selectedOverlayId ? overlayTemplateUrlDark : (bulkDealership ? bulkDealership.templateUrlDark : null),
                                      layoutMetadata: selectedOverlayId ? overlayLayoutMetadata : (bulkDealership ? bulkDealership.layoutMetadata : null),
                                      safeZoneBbox: selectedOverlayId ? overlaySafeZoneBbox : (bulkDealership ? bulkDealership.safeZoneBbox : null),
                                      dealershipCode: selectedOverlayId ? overlayDealershipCode : (bulkDealership ? bulkDealership.code : ''),
                                      selectedOverlayId: selectedOverlayId,
                                      aspectRatio: selectedOverlayId ? (selectedOverlayDealer ? selectedOverlayDealer.aspectRatio : null) : (bulkDealership ? bulkDealership.aspectRatio : null)
                                    });
                                  }}
                                />
                              );
                            })}
                          </div>
                        </div>
                      );
                    });
                  })()}
                </div>
              ))}
            </div>
          </div>
        )}
        
        {currentTab === 'template-onboarding' && (
          <TemplateOnboardingPanel dealerships={dealerships} API_BASE_URL={API_BASE_URL} />
        )}
      </>

      </main>

      {/* Footer */}
      <footer style={{ 
        padding: '24px 0', 
        borderTop: '1px solid hsl(var(--border-color))', 
        textAlign: 'center', 
        fontSize: '0.7rem', 
        color: 'hsl(var(--text-muted))', 
        fontFamily: 'monospace',
        marginTop: '40px'
      }}>
        AI Pipeline Engine &bull; Secure Internal Prototype
      </footer>

      {/* Pre-flight Prompt Editor Panel Overlay */}
      {showPreflightPanel && (
        <div 
          className="lightbox-modal"
          style={{ zIndex: 9998, backdropFilter: 'blur(16px)' }}
        >
          <div 
            style={{
              background: 'hsl(var(--bg-secondary))',
              border: '1px solid hsl(var(--border-color))',
              borderRadius: 'var(--radius-lg)',
              padding: '32px',
              display: 'flex',
              flexDirection: 'column',
              gap: '24px',
              maxWidth: '850px',
              width: '95%',
              maxHeight: '90vh',
              overflowY: 'auto',
              boxShadow: 'var(--shadow-lg)',
              position: 'relative'
            }}
            onClick={(e) => e.stopPropagation()}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <div>
                <span className="header-badge" style={{ marginBottom: '8px' }}>
                  <Sparkles className="w-3 h-3 animate-pulse" /> Pre-flight Control
                </span>
                <h3 className="title-gradient" style={{ fontSize: '1.5rem', fontWeight: 800, margin: 0 }}>
                  Perfect Generation Panel
                </h3>
                <p style={{ fontSize: '0.8rem', color: 'hsl(var(--text-secondary))', marginTop: '4px' }}>
                  Review and edit LLM-blended prompts before credits are burned.
                </p>
              </div>
              <button 
                onClick={() => setShowPreflightPanel(false)}
                className="btn-icon"
                style={{ cursor: 'pointer', display: 'flex', alignItems: 'center', justifyContent: 'center', width: '36px', height: '36px' }}
              >
                <X className="w-5 h-5 text-white" />
              </button>
            </div>

            {/* Preflight Task List */}
            <div style={{ display: 'flex', flexDirection: 'column', gap: '20px', margin: '16px 0' }}>
              {preflightTasks === null ? (
                <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '12px', padding: '40px 0' }}>
                  <RefreshCw className="w-8 h-8 text-[hsl(var(--primary))] animate-spin" />
                  <span style={{ fontSize: '0.9rem', color: 'hsl(var(--text-secondary))' }}>
                    Running pre-flight rules evaluation and blending prompts...
                  </span>
                </div>
              ) : preflightTasks.length === 0 ? (
                <div style={{ color: 'hsl(var(--error))', textAlign: 'center', padding: '20px' }}>
                  No campaign graphics matched your target region.
                </div>
              ) : (
                preflightTasks.map((task, index) => (
                  <div 
                    key={index} 
                    style={{
                      background: 'rgba(255,255,255,0.02)',
                      border: '1.5px solid hsl(var(--border-color))',
                      borderRadius: 'var(--radius-md)',
                      padding: '20px',
                      display: 'flex',
                      flexDirection: 'column',
                      gap: '12px'
                    }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '8px' }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                        <span style={{ 
                          fontSize: '0.7rem', 
                          fontWeight: 800, 
                          textTransform: 'uppercase', 
                          background: 'hsl(var(--primary) / 0.15)', 
                          color: 'hsl(var(--primary))',
                          padding: '2px 8px',
                          borderRadius: 'var(--radius-sm)'
                        }}>
                          {task.month}
                        </span>
                        <span style={{ fontSize: '0.9rem', fontWeight: 800, color: '#fff' }}>
                          {task.festival_name}
                        </span>
                      </div>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                        <span className="model-pill" style={{ margin: 0, fontSize: '0.7rem' }}>
                          Model: {task.model}
                        </span>
                        <span style={{ 
                          fontSize: '0.7rem', 
                          color: 'hsl(var(--text-secondary))',
                          fontFamily: 'monospace',
                          background: 'rgba(0,0,0,0.2)',
                          padding: '2px 6px',
                          borderRadius: 'var(--radius-sm)',
                          border: '1px solid rgba(255,255,255,0.05)'
                        }}>
                          AR: {task.aspect_ratio} (Locked)
                        </span>
                      </div>
                    </div>

                    <div className="form-group" style={{ margin: 0 }}>
                      <label className="form-label" style={{ fontSize: '0.7rem', color: 'hsl(var(--text-muted))' }}>
                        Synthesized Prompt (Editable)
                      </label>
                      <textarea
                        value={task.final_prompt}
                        onChange={(e) => {
                          const updated = [...preflightTasks];
                          updated[index].final_prompt = e.target.value;
                          setPreflightTasks(updated);
                        }}
                        className="form-control"
                        rows={3}
                        style={{
                          width: '100%',
                          resize: 'vertical',
                          fontFamily: 'monospace',
                          fontSize: '0.8rem',
                          lineHeight: '1.4',
                          background: 'rgba(0,0,0,0.2)'
                        }}
                      />
                    </div>
                  </div>
                ))
              )}
            </div>

            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '12px' }}>
              <button
                onClick={() => setShowPreflightPanel(false)}
                className="btn btn-secondary"
                disabled={loading}
                style={{ fontSize: '0.9rem', padding: '10px 20px', borderRadius: 'var(--radius-sm)' }}
              >
                Cancel
              </button>
              <button
                onClick={handleConfirmGenerate}
                className="btn btn-primary"
                disabled={loading || !preflightTasks || preflightTasks.length === 0}
                style={{ fontSize: '0.9rem', padding: '10px 24px', borderRadius: 'var(--radius-sm)' }}
              >
                {loading ? (
                  <>
                    <RefreshCw className="w-4 h-4 animate-spin" />
                    Generating Campaign...
                  </>
                ) : (
                  'Approve & Start Campaign Generation 🚀'
                )}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Lightbox Modal Overlay */}
      {activeLightboxImage && (
        <div 
          className="lightbox-modal"
          onClick={() => setActiveLightboxImage(null)}
        >
          <div 
            className="lightbox-content"
            onClick={(e) => e.stopPropagation()}
            style={{
              background: 'hsl(var(--bg-secondary))',
              border: '1px solid hsl(var(--border-color))',
              borderRadius: 'var(--radius-lg)',
              padding: '24px',
              display: 'flex',
              flexDirection: 'column',
              gap: '16px',
              maxWidth: '800px',
              width: '90%',
              boxShadow: 'var(--shadow-lg)'
            }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                <span className="header-badge" style={{ margin: 0 }}>
                  {activeLightboxImage.model}
                </span>
                <span style={{ fontSize: '0.9rem', fontWeight: 800, color: 'hsl(var(--text-primary))' }}>
                  {activeLightboxImage.festival_name}
                </span>
              </div>
              <button 
                onClick={() => setActiveLightboxImage(null)}
                className="btn-icon"
                style={{ cursor: 'pointer', display: 'flex', alignItems: 'center', justifyContent: 'center', width: '30px', height: '30px' }}
              >
                <X className="w-4 h-4 text-white" />
              </button>
            </div>

            {(() => {
              const baseImgUrl = activeLightboxImage.image_url ? (activeLightboxImage.image_url.startsWith('http') ? activeLightboxImage.image_url : `${API_BASE_URL}${activeLightboxImage.image_url}`) : null;
              const ar = activeLightboxImage.aspectRatio;
              const tplWidth = ar === '16:9' ? 1920 : 1080;
              const tplHeight = ar === '4:5' ? 1350 : 1080;

              let parsedSafeZoneBbox = activeLightboxImage.safeZoneBbox;
              if (parsedSafeZoneBbox && typeof parsedSafeZoneBbox === 'string') {
                try {
                  parsedSafeZoneBbox = JSON.parse(parsedSafeZoneBbox);
                } catch (e) {
                  console.error("Failed to parse safeZoneBbox in Lightbox:", e);
                  parsedSafeZoneBbox = null;
                }
              }

              const safeStyles = parsedSafeZoneBbox && activeLightboxImage.resolvedTemplateUrl ? {
                position: 'absolute',
                left: `${(parsedSafeZoneBbox.safe_x / tplWidth) * 100}%`,
                top: `${(parsedSafeZoneBbox.safe_y / tplHeight) * 100}%`,
                width: `${(parsedSafeZoneBbox.safe_width / tplWidth) * 100}%`,
                height: `${(parsedSafeZoneBbox.safe_height / tplHeight) * 100}%`,
                objectFit: 'cover'
              } : {
                position: 'absolute',
                top: 0,
                left: 0,
                width: '100%',
                height: '100%',
                objectFit: 'cover'
              };

              const brand = activeLightboxImage.brand;
              const footerUrl = activeLightboxImage.footerUrl;
              const resolvedTemplateUrl = activeLightboxImage.resolvedTemplateUrl;
              const selectedOverlayId = activeLightboxImage.selectedOverlayId;

              return (
                <div 
                  style={{ 
                    position: 'relative', 
                    overflow: 'hidden', 
                    borderRadius: 'var(--radius-md)', 
                    background: '#060913', 
                    width: '100%', 
                    maxWidth: ar === '16:9' ? 'calc(60vh * 16 / 9)' : (ar === '4:5' ? 'calc(60vh * 4 / 5)' : '60vh'),
                    margin: '0 auto',
                    aspectRatio: ar === '16:9' ? '16/9' : (ar === '4:5' ? '4/5' : '1/1'),
                    boxShadow: '0 10px 30px rgba(0, 0, 0, 0.5)',
                    border: '1px solid rgba(255, 255, 255, 0.05)'
                  }}
                >
                  {baseImgUrl ? (
                    <div style={{ position: 'absolute', top: 0, left: 0, width: '100%', height: '100%' }}>
                      {!selectedOverlayId ? (
                        /* Pre-composed final image directly from backend */
                        <img
                          src={baseImgUrl}
                          alt={activeLightboxImage.festival_name}
                          style={{
                            position: 'absolute',
                            top: 0,
                            left: 0,
                            width: '100%',
                            height: '100%',
                            objectFit: 'cover'
                          }}
                        />
                      ) : (
                        /* Dynamic overlay view based on raw background image */
                        <>
                          {/* Layer 0 (Full Background AI Image) */}
                          <img
                            src={baseImgUrl.replace('/final/', '/')}
                            alt=""
                            style={{
                              position: 'absolute',
                              top: 0,
                              left: 0,
                              width: '100%',
                              height: '100%',
                              objectFit: 'cover'
                            }}
                          />
                          
                          {/* Layer 1 (Base AI Image) */}
                          <img
                            src={baseImgUrl.replace('/final/', '/')}
                            alt={activeLightboxImage.festival_name}
                            style={safeStyles}
                          />
                          
                          {/* Layer 2: Modular Overlay / Legacy Overlay Fallback */}
                          {brand && footerUrl ? (
                            <>
                              {/* Layer 2a (The Footer): local dealership address bar */}
                              {footerUrl && (
                                <img
                                  src={footerUrl.startsWith('http') ? footerUrl : `${API_BASE_URL}${footerUrl}`}
                                  alt="Dealership Footer"
                                  className="absolute bottom-0 w-full h-auto object-contain"
                                  style={{
                                    zIndex: 10,
                                    pointerEvents: 'none'
                                  }}
                                  crossOrigin="anonymous"
                                />
                              )}

                              {/* Layer 2b (The Brand Logo): brand configuration logo */}
                              {brand.masterLogoUrl && (
                                <img
                                  src={brand.masterLogoUrl.startsWith('http') ? brand.masterLogoUrl : `${API_BASE_URL}${brand.masterLogoUrl}`}
                                  alt="Brand Logo"
                                  className={`absolute ${(brand.logoConfig?.marginY) || 'top-6'} ${(brand.logoConfig?.marginX) || 'left-6'} ${(brand.logoConfig?.scale) || 'w-16 md:w-24'} object-contain`}
                                  style={{
                                    zIndex: 11,
                                    pointerEvents: 'none'
                                  }}
                                  crossOrigin="anonymous"
                                />
                              )}
                            </>
                          ) : (
                            <>
                              {/* Legacy single-image template overlay */}
                              {selectedOverlayId && resolvedTemplateUrl && (
                                <img
                                  src={resolvedTemplateUrl.startsWith('http') ? resolvedTemplateUrl : `${API_BASE_URL}${resolvedTemplateUrl}`}
                                  alt="Dealership Template Overlay"
                                  style={{
                                    position: 'absolute',
                                    top: 0,
                                    left: 0,
                                    width: '100%',
                                    height: '100%',
                                    objectFit: 'fill',
                                    pointerEvents: 'none',
                                    zIndex: 10
                                  }}
                                  crossOrigin="anonymous"
                                />
                              )}
                              
                              {/* Fallback Template Overlay (if selectedOverlayId is not active) */}
                              {!selectedOverlayId && resolvedTemplateUrl && (
                                <img
                                  src={resolvedTemplateUrl.startsWith('http') ? resolvedTemplateUrl : `${API_BASE_URL}${resolvedTemplateUrl}`}
                                  alt="Dealership Template Overlay"
                                  style={{
                                    position: 'absolute',
                                    top: 0,
                                    left: 0,
                                    width: '100%',
                                    height: '100%',
                                    objectFit: 'fill',
                                    pointerEvents: 'none',
                                    zIndex: 1
                                  }}
                                  crossOrigin="anonymous"
                                />
                              )}
                            </>
                          )}
                        </>
                      )}
                    </div>
                  ) : (
                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100%', color: 'hsl(var(--text-muted))' }}>
                      No Image Asset
                    </div>
                  )}
                </div>
              );
            })()}

            <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', padding: '16px', background: 'rgba(0,0,0,0.15)', borderRadius: 'var(--radius-md)', border: '1px solid rgba(255,255,255,0.03)' }}>
              <span style={{ fontSize: '0.65rem', color: 'hsl(var(--text-secondary))', fontWeight: 800, textTransform: 'uppercase' }}>Generation Prompt</span>
              <p style={{ fontSize: '0.75rem', color: 'hsl(var(--text-primary))', lineHeight: '1.5', margin: 0, fontFamily: 'monospace' }}>
                {activeLightboxImage.prompt}
              </p>
            </div>
            
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '10px' }}>
              <a 
                href={`${API_BASE_URL}${activeLightboxImage.image_url}`}
                download={`${activeLightboxImage.festival_name}_${activeLightboxImage.model}.png`}
                target="_blank"
                rel="noreferrer"
                className="btn btn-secondary"
                style={{ fontSize: '0.8rem', padding: '8px 16px', borderRadius: 'var(--radius-sm)' }}
              >
                <Download className="w-4 h-4" /> Download Raw Image
              </a>
              {((activeLightboxImage.brand && activeLightboxImage.footerUrl) || activeLightboxImage.resolvedTemplateUrl) && (
                <button 
                  onClick={(e) => handleDownloadLightboxBranded(e, activeLightboxImage)}
                  disabled={lightboxMerging}
                  className="btn btn-primary"
                  style={{ 
                    fontSize: '0.8rem', 
                    padding: '8px 16px', 
                    borderRadius: 'var(--radius-sm)',
                    background: 'linear-gradient(to right, #10b981, #059669)',
                    border: 'none',
                    color: 'white',
                    fontWeight: 'bold',
                    display: 'inline-flex',
                    alignItems: 'center',
                    gap: '6px'
                  }}
                >
                  {lightboxMerging ? (
                    <>
                      <Loader2 className="w-4 h-4 animate-spin" />
                      <span>Merging...</span>
                    </>
                  ) : (
                    <>
                      <Download className="w-4 h-4" />
                      <span>Download Branded Banner ⬇️</span>
                    </>
                  )}
                </button>
              )}
            </div>
          </div>
        </div>
      )}

      <style>{`
        .hover-zoom:hover {
          transform: scale(1.03);
        }
        .hover-opacity-overlay:hover {
          opacity: 1 !important;
        }
      `}</style>
    </div>
  );
}

function TemplateOnboardingPanel({ dealerships, API_BASE_URL }) {
  const [selectedDealerId, setSelectedDealerId] = useState('');
  const [templateName, setTemplateName] = useState('');
  const [aspectRatio, setAspectRatio] = useState('4:5');
  const [selectedFile, setSelectedFile] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [resolvedTemplate, setResolvedTemplate] = useState(null);
  const [error, setError] = useState(null);
  const [dragActive, setDragActive] = useState(false);

  useEffect(() => {
    if (dealerships && dealerships.length > 0) {
      setSelectedDealerId((dealerships[0]._id || dealerships[0].id)?.toString());
      setTemplateName(`${dealerships[0].name} Corporate Template`);
    }
  }, [dealerships]);

  const handleDealerChange = (e) => {
    setSelectedDealerId(e.target.value);
    const dealer = dealerships.find(d => d && (d._id || d.id)?.toString() === e.target.value?.toString());
    if (dealer) {
      setTemplateName(`${dealer.name} Corporate Template`);
    }
  };

  const handleDrag = (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === "dragenter" || e.type === "dragover") {
      setDragActive(true);
    } else if (e.type === "dragleave") {
      setDragActive(false);
    }
  };

  const handleDrop = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      setSelectedFile(e.dataTransfer.files[0]);
    }
  };

  const handleFileChange = (e) => {
    if (e.target.files && e.target.files[0]) {
      setSelectedFile(e.target.files[0]);
    }
  };

  const handleUpload = async (e) => {
    e.preventDefault();
    if (!selectedDealerId || !selectedFile) {
      setError("Please select a dealership showroom and choose a file first.");
      return;
    }
    setUploading(true);
    setError(null);
    setResolvedTemplate(null);

    const dealer = dealerships.find(d => d && (d._id || d.id)?.toString() === selectedDealerId?.toString());
    if (!dealer) {
      setError("Selected dealership is invalid.");
      setUploading(false);
      return;
    }

    const formData = new FormData();
    formData.append("file", selectedFile);

    try {
      const url = `${API_BASE_URL}/api/templates/upload?dealership_code=${encodeURIComponent(dealer.code)}&name=${encodeURIComponent(templateName)}&aspect_ratio=${encodeURIComponent(aspectRatio)}`;
      const res = await fetch(url, {
        method: "POST",
        body: formData
      });

      if (!res.ok) {
        const errData = await res.json();
        throw new Error(errData.detail || "Template onboarding analysis failed.");
      }

      const data = await res.json();
      setResolvedTemplate(data.template);
    } catch (err) {
      console.error(err);
      setError(err.message);
    } finally {
      setUploading(false);
    }
  };

  const getOverlayStyle = (box, color, name) => {
    if (!resolvedTemplate || !box) return {};
    const cw = resolvedTemplate.canvas_width;
    const ch = resolvedTemplate.canvas_height;
    return {
      position: 'absolute',
      left: `${(box.x / cw) * 100}%`,
      top: `${(box.y / ch) * 100}%`,
      width: `${(box.w / cw) * 100}%`,
      height: `${(box.h / ch) * 100}%`,
      border: `2px dashed ${color}`,
      backgroundColor: `${color}1A`,
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      pointerEvents: 'none',
      zIndex: 10
    };
  };

  return (
    <div className="console-grid animate-fade-in-up" style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '32px' }}>
      {/* Upload settings block */}
      <div className="glass-panel" style={{ padding: '36px', display: 'flex', flexDirection: 'column', gap: '24px', borderTop: '2.5px solid hsl(var(--primary))' }}>
        <div>
          <span className="header-badge" style={{ marginBottom: '12px' }}>
            <Layers className="w-3.5 h-3.5" /> Template Onboarding System
          </span>
          <h2 className="title-gradient" style={{ fontSize: '1.8rem', fontWeight: 800, margin: '8px 0 0 0' }}>
            Onboard Layout
          </h2>
          <p style={{ fontSize: '0.8rem', color: 'hsl(var(--text-secondary))', marginTop: '8px', lineHeight: '1.4' }}>
            Upload a transparent PSD or PNG banner design. The layout analyzer automatically parses overlay safe zones.
          </p>
        </div>

        {error && (
          <div className="alert-banner alert-banner-error" style={{ fontSize: '0.78rem' }}>
            {error}
          </div>
        )}

        <form onSubmit={handleUpload} style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
          <div className="form-group flex flex-col gap-2">
            <label className="form-label" style={{ fontSize: '0.8rem', fontWeight: 700 }}>Select Dealership Showroom</label>
            <select
              value={selectedDealerId}
              onChange={handleDealerChange}
              className="form-control"
              style={{ width: '100%', padding: '10px', borderRadius: '6px', background: 'rgba(255,255,255,0.05)', border: '1px solid rgba(255,255,255,0.1)', color: '#fff' }}
            >
              {dealerships.map(d => (
                <option key={d._id} value={d._id} style={{ background: '#0a0d1a', color: '#fff' }}>
                  {d.name} ({d.location})
                </option>
              ))}
            </select>
          </div>

          <div className="form-group flex flex-col gap-2">
            <label className="form-label" style={{ fontSize: '0.8rem', fontWeight: 700 }}>Template Layout Name</label>
            <input
              type="text"
              value={templateName}
              onChange={(e) => setTemplateName(e.target.value)}
              className="form-control"
              style={{ width: '100%', padding: '10px', borderRadius: '6px', background: 'rgba(255,255,255,0.05)', border: '1px solid rgba(255,255,255,0.1)', color: '#fff' }}
              required
            />
          </div>

          <div className="form-group flex flex-col gap-2">
            <label className="form-label" style={{ fontSize: '0.8rem', fontWeight: 700 }}>Canvas Aspect Ratio</label>
            <select
              value={aspectRatio}
              onChange={(e) => setAspectRatio(e.target.value)}
              className="form-control"
              style={{ width: '100%', padding: '10px', borderRadius: '6px', background: 'rgba(255,255,255,0.05)', border: '1px solid rgba(255,255,255,0.1)', color: '#fff' }}
            >
              <option value="4:5" style={{ background: '#0a0d1a', color: '#fff' }}>4:5 Portrait (Recommended)</option>
              <option value="1:1" style={{ background: '#0a0d1a', color: '#fff' }}>1:1 Square</option>
              <option value="16:9" style={{ background: '#0a0d1a', color: '#fff' }}>16:9 Landscape</option>
              <option value="9:16" style={{ background: '#0a0d1a', color: '#fff' }}>9:16 Stories</option>
            </select>
          </div>

          {/* Drag & drop file area */}
          <div 
            className={`file-dropzone ${dragActive ? 'active' : ''} ${selectedFile ? 'has-file' : ''}`}
            onDragEnter={handleDrag}
            onDragOver={handleDrag}
            onDragLeave={handleDrag}
            onDrop={handleDrop}
            style={{
              border: '2px dashed rgba(255,255,255,0.15)',
              borderRadius: 'var(--radius-md)',
              padding: '40px 20px',
              textAlign: 'center',
              background: dragActive ? 'rgba(59,130,246,0.05)' : 'rgba(255,255,255,0.01)',
              cursor: 'pointer',
              position: 'relative',
              transition: 'all 0.3s ease'
            }}
            onClick={() => document.getElementById('template-file-input').click()}
          >
            <input
              id="template-file-input"
              type="file"
              accept=".png,.psd"
              onChange={handleFileChange}
              style={{ display: 'none' }}
            />
            {selectedFile ? (
              <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '8px' }}>
                <Layers className="w-10 h-10 text-emerald-400" />
                <span style={{ fontSize: '0.85rem', fontWeight: 700 }}>{selectedFile.name}</span>
                <span style={{ fontSize: '0.7rem', color: 'hsl(var(--text-secondary))' }}>
                  {(selectedFile.size / (1024 * 1024)).toFixed(2)} MB &bull; Click to replace file
                </span>
              </div>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '8px' }}>
                <Layers className="w-10 h-10 text-slate-400" />
                <span style={{ fontSize: '0.85rem', fontWeight: 600 }}>Drag and drop design template here</span>
                <span style={{ fontSize: '0.7rem', color: 'hsl(var(--text-secondary))' }}>
                  Accepts transparent PNG or layered PSD formats
                </span>
              </div>
            )}
          </div>

          <button
            type="submit"
            disabled={uploading || !selectedFile}
            className="btn btn-primary"
            style={{ width: '100%', padding: '12px', fontSize: '0.9rem', display: 'flex', justifyContent: 'center', alignItems: 'center', gap: '8px', cursor: (uploading || !selectedFile) ? 'not-allowed' : 'pointer' }}
          >
            {uploading ? (
              <>
                <Loader2 className="w-4.5 h-4.5 animate-spin" />
                <span>Analyzing template...</span>
              </>
            ) : (
              <>
                <Sparkles className="w-4.5 h-4.5" />
                <span>Onboard and Extract Coordinates</span>
              </>
            )}
          </button>
        </form>
      </div>

      {/* Coordinate Preview block */}
      <div className="glass-panel flex flex-col gap-6" style={{ padding: '36px', borderTop: '2.5px solid hsl(var(--secondary))', minHeight: '100%' }}>
        <div>
          <h3 className="title-gradient" style={{ fontSize: '1.4rem', fontWeight: 800, margin: 0 }}>
            Layout Coordinate Bounds
          </h3>
          <p style={{ fontSize: '0.78rem', color: 'hsl(var(--text-secondary))', marginTop: '4px' }}>
            Visual projection of the automatically extracted boundaries.
          </p>
        </div>

        {resolvedTemplate ? (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
            {/* Visual canvas preview with CSS overlays */}
            <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center' }}>
              <div style={{
                position: 'relative',
                width: '100%',
                maxWidth: '380px',
                aspectRatio: resolvedTemplate.aspect_ratio === '16:9' ? '16/9' : (resolvedTemplate.aspect_ratio === '4:5' ? '4/5' : '1/1'),
                background: '#040712',
                border: '1px solid rgba(255,255,255,0.08)',
                borderRadius: '8px',
                overflow: 'hidden',
                boxShadow: '0 8px 32px rgba(0,0,0,0.4)'
              }}>
                {/* Background preview image */}
                <img
                  src={`${API_BASE_URL}${resolvedTemplate.template_url}`}
                  alt="Onboarded template"
                  style={{ width: '100%', height: '100%', objectFit: 'fill' }}
                />

                {/* CSS Coordinate overlays */}
                <div style={getOverlayStyle(resolvedTemplate.hero, '#3b82f6', 'Hero safe zone')}>
                  <span style={{ fontSize: '7px', color: '#3b82f6', background: 'rgba(4,7,18,0.85)', padding: '1px 3px', borderRadius: '2px', fontWeight: 800 }}>HERO WINDOW</span>
                </div>
                <div style={getOverlayStyle(resolvedTemplate.logo, '#ec4899', 'Logo area')}>
                  <span style={{ fontSize: '7px', color: '#ec4899', background: 'rgba(4,7,18,0.85)', padding: '1px 3px', borderRadius: '2px', fontWeight: 800 }}>LOGO</span>
                </div>
                <div style={getOverlayStyle(resolvedTemplate.headline, '#eab308', 'Headline area')}>
                  <span style={{ fontSize: '7px', color: '#eab308', background: 'rgba(4,7,18,0.85)', padding: '1px 3px', borderRadius: '2px', fontWeight: 800 }}>HEADLINE</span>
                </div>
                <div style={getOverlayStyle(resolvedTemplate.offer, '#10b981', 'Offer area')}>
                  <span style={{ fontSize: '7px', color: '#10b981', background: 'rgba(4,7,18,0.85)', padding: '1px 3px', borderRadius: '2px', fontWeight: 800 }}>OFFER</span>
                </div>
                <div style={getOverlayStyle(resolvedTemplate.footer, '#8b5cf6', 'Footer area')}>
                  <span style={{ fontSize: '7px', color: '#8b5cf6', background: 'rgba(4,7,18,0.85)', padding: '1px 3px', borderRadius: '2px', fontWeight: 800 }}>FOOTER</span>
                </div>
              </div>
            </div>

            {/* Coordinate grid details list */}
            <div className="terminal-block" style={{ padding: '16px', fontSize: '11px', display: 'flex', flexDirection: 'column', gap: '8px' }}>
              <div style={{ borderBottom: '1px solid rgba(255,255,255,0.06)', paddingBottom: '6px', fontWeight: 700, color: 'hsl(var(--secondary))' }}>
                DATABASE COORDINATES EXTRACTED:
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '8px', fontFamily: 'monospace' }}>
                <div>Canvas size: {resolvedTemplate.canvas_width}x{resolvedTemplate.canvas_height} px</div>
                <div>Aspect ratio: {resolvedTemplate.aspect_ratio}</div>
                <div>Hero space: x={resolvedTemplate.hero.x}, y={resolvedTemplate.hero.y}, w={resolvedTemplate.hero.w}, h={resolvedTemplate.hero.h}</div>
                <div>Headline box: x={resolvedTemplate.headline.x}, y={resolvedTemplate.headline.y}, w={resolvedTemplate.headline.w}, h={resolvedTemplate.headline.h}</div>
                <div>Logo box: x={resolvedTemplate.logo.x}, y={resolvedTemplate.logo.y}, w={resolvedTemplate.logo.w}, h={resolvedTemplate.logo.h}</div>
                <div>Offer box: x={resolvedTemplate.offer.x}, y={resolvedTemplate.offer.y}, w={resolvedTemplate.offer.w}, h={resolvedTemplate.offer.h}</div>
                <div style={{ gridColumn: 'span 2' }}>Footer zone: x={resolvedTemplate.footer.x}, y={resolvedTemplate.footer.y}, w={resolvedTemplate.footer.w}, h={resolvedTemplate.footer.h}</div>
              </div>
              <div style={{ color: '#10b981', fontWeight: 700, marginTop: '4px' }}>
                STATUS: Active template registered successfully.
              </div>
            </div>
          </div>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', padding: '60px 0', textAlign: 'center', color: 'hsl(var(--text-muted))', border: '1px dashed rgba(255,255,255,0.06)', borderRadius: '8px' }}>
            <Layers className="w-8 h-8 mb-3 animate-pulse" style={{ opacity: 0.3 }} />
            <p style={{ fontSize: '0.75rem', maxWidth: '280px', lineHeight: '1.4' }}>
              Upload and analyze a design template to see live safe-zone previews and parsed coordinates.
            </p>
          </div>
        )}
      </div>
    </div>
  );
}
