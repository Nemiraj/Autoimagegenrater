import React, { useState, useEffect } from 'react';
import { Upload, Settings, Save, Image as ImageIcon, Loader2, CheckCircle, AlertTriangle } from 'lucide-react';

const API_BASE_URL = 'http://localhost:8000';

export default function BrandAssetManager({
  activeBrandId = null,
  inline = false,
  onConfigChange = null,
  onLogoUrlChange = null
}) {
  const [brands, setBrands] = useState([]);
  const [selectedBrandId, setSelectedBrandId] = useState('');
  const [selectedBrand, setSelectedBrand] = useState(null);
  
  // Placement Control States
  const [position, setPosition] = useState('top-right');
  const [scaleNum, setScaleNum] = useState(24); // slider mapping to w-24, w-16, etc.
  const [marginX, setMarginX] = useState('right-6');
  const [marginY, setMarginY] = useState('top-6');
  
  const [logoUrl, setLogoUrl] = useState('');
  
  const [loading, setLoading] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);
  const [successMsg, setSuccessMsg] = useState('');

  // Fetch all brands on load
  useEffect(() => {
    fetchBrands();
  }, []);

  // Sync activeBrandId when it changes from the parent component
  useEffect(() => {
    if (activeBrandId) {
      setSelectedBrandId(activeBrandId.toString());
    }
  }, [activeBrandId]);

  const fetchBrands = async () => {
    setLoading(true);
    try {
      const res = await fetch(`${API_BASE_URL}/api/brands`);
      if (!res.ok) throw new Error('Failed to load brands');
      const data = await res.json();
      setBrands(data);
      if (data.length > 0) {
        // Use activeBrandId if provided, otherwise default to first brand
        const defaultId = activeBrandId ? activeBrandId.toString() : data[0].id.toString();
        setSelectedBrandId(defaultId);
      }
    } catch (err) {
      console.error(err);
      setError('Could not fetch brands.');
    } finally {
      setLoading(false);
    }
  };

  // Sync selected brand details
  useEffect(() => {
    const brand = brands.find(b => b.id.toString() === selectedBrandId);
    setSelectedBrand(brand || null);
    if (brand) {
      setLogoUrl(brand.logo_url || '');
      const config = brand.logo_config || {
        position: 'top-right',
        scale: 'w-24',
        marginX: 'right-6',
        marginY: 'top-6'
      };
      setPosition(config.position || 'top-right');
      setMarginX(config.marginX || 'right-6');
      setMarginY(config.marginY || 'top-6');
      
      // Try to parse scale string (e.g. 'w-24') into number
      let num = 24;
      if (config.scale && typeof config.scale === 'string') {
        const match = config.scale.match(/w-(\d+)/);
        if (match) {
          num = parseInt(match[1], 10);
        }
      }
      setScaleNum(num);
    }
  }, [selectedBrandId, brands]);

  // Propagate config changes to parent for real-time overlay previews in gallery
  useEffect(() => {
    if (inline && onConfigChange && selectedBrand) {
      onConfigChange({
        position,
        scale: `w-${scaleNum}`,
        marginX,
        marginY
      });
    }
  }, [position, scaleNum, marginX, marginY, inline, selectedBrand]);

  // Propagate logo URL changes to parent
  useEffect(() => {
    if (inline && onLogoUrlChange && selectedBrand) {
      onLogoUrlChange(logoUrl);
    }
  }, [logoUrl, inline, selectedBrand]);

  // Handle Position Change (autofills margins for ease)
  const handlePositionChange = (pos) => {
    setPosition(pos);
    if (pos === 'top-left') {
      setMarginX('left-6');
      setMarginY('top-6');
    } else if (pos === 'top-right') {
      setMarginX('right-6');
      setMarginY('top-6');
    } else if (pos === 'center-top') {
      setMarginX('left-1/2 -translate-x-1/2');
      setMarginY('top-6');
    }
  };

  // Handle File Upload
  const handleLogoUpload = async (e) => {
    const file = e.target.files[0];
    if (!file || !selectedBrand) return;

    const formData = new FormData();
    formData.append('file', file);

    setUploading(true);
    setError(null);
    setSuccessMsg('');
    try {
      const res = await fetch(`${API_BASE_URL}/api/brands/${selectedBrand.id}/upload-logo`, {
        method: 'POST',
        body: formData
      });
      if (!res.ok) {
        const errData = await res.json();
        throw new Error(errData.detail || 'Upload failed');
      }
      const data = await res.json();
      setLogoUrl(data.logo_url);
      setSuccessMsg('Logo uploaded successfully!');
      
      // Update local brand state
      setBrands(prev => prev.map(b => b.id === selectedBrand.id ? { ...b, logo_url: data.logo_url } : b));
    } catch (err) {
      console.error(err);
      setError(err.message || 'Failed to upload logo image.');
    } finally {
      setUploading(false);
    }
  };

  // Save Settings
  const handleSave = async () => {
    if (!selectedBrand) return;

    setSaving(true);
    setError(null);
    setSuccessMsg('');

    const logoConfig = {
      position,
      scale: `w-${scaleNum}`,
      marginX,
      marginY
    };

    try {
      const res = await fetch(`${API_BASE_URL}/api/brands/${selectedBrand.id}`, {
        method: 'PUT',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          logo_config: logoConfig,
          logo_url: logoUrl
        })
      });
      if (!res.ok) throw new Error('Failed to update brand config');
      
      setSuccessMsg('Brand assets saved successfully!');
      
      // Update local brands state
      setBrands(prev => prev.map(b => b.id === selectedBrand.id ? { ...b, logo_config: logoConfig, logo_url: logoUrl } : b));
    } catch (err) {
      console.error(err);
      setError('Failed to save configuration.');
    } finally {
      setSaving(false);
    }
  };

  // Resolve Tailwind classes dynamically for the preview logo positioning
  const getPreviewClasses = () => {
    const classList = ['absolute', 'object-contain', 'transition-all', 'duration-200'];
    
    // Position classes
    if (position === 'top-left') {
      classList.push('top-4', 'left-4');
    } else if (position === 'top-right') {
      classList.push('top-4', 'right-4');
    } else if (position === 'center-top') {
      classList.push('top-4', 'left-1/2', '-translate-x-1/2');
    }

    // Scale mapping to width classes
    classList.push(`w-${scaleNum}`);

    return classList.join(' ');
  };

  // Render Compact Inline Form
  if (inline) {
    if (!selectedBrand) {
      return (
        <div className="flex items-center gap-2 text-sm text-[hsl(var(--text-secondary))] p-3 animate-pulse">
          <Loader2 className="w-4 h-4 animate-spin text-[hsl(var(--primary))]" />
          <span>Syncing brand assets...</span>
        </div>
      );
    }
    return (
      <div className="flex flex-col gap-4 bg-white/5 p-5 rounded-xl border border-white/10 animate-fade-in">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <span style={{ fontSize: '0.85rem', fontWeight: 800, color: 'hsl(var(--secondary))', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
            Branding Overlay Configurator
          </span>
          <span className="header-badge" style={{ fontSize: '0.65rem', background: 'hsl(var(--primary) / 0.15)', color: 'hsl(var(--primary))' }}>
            {selectedBrand.name} Config
          </span>
        </div>

        {error && (
          <div className="alert-banner alert-banner-error mb-2 flex items-center gap-2 text-xs p-2.5">
            <AlertTriangle className="w-4 h-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {successMsg && (
          <div className="alert-banner alert-banner-success mb-2 flex items-center gap-2 bg-emerald-500/10 border border-emerald-500/20 text-emerald-400 p-2.5 rounded-lg text-xs">
            <CheckCircle className="w-4 h-4 shrink-0" />
            <span>{successMsg}</span>
          </div>
        )}

        {/* Logo File Uploader */}
        <div className="form-group flex flex-col gap-1.5">
          <label className="form-label" style={{ fontSize: '0.75rem', marginBottom: 0 }}>Transparent Brand Logo (.PNG)</label>
          <div className="flex items-center gap-4">
            <div className="relative flex-grow">
              <input
                type="file"
                accept=".png,.jpg,.jpeg"
                onChange={handleLogoUpload}
                disabled={uploading}
                className="absolute inset-0 w-full h-full opacity-0 cursor-pointer z-10"
              />
              <div className="form-control flex items-center justify-between p-2.5 bg-white/5 border border-white/10 rounded-lg cursor-pointer hover:bg-white/10 transition-colors text-xs">
                <span className="text-sm text-[hsl(var(--text-secondary))] overflow-hidden text-ellipsis whitespace-nowrap max-w-[250px]">
                  {logoUrl ? logoUrl.split('/').pop() : 'Choose logo file...'}
                </span>
                {uploading ? (
                  <Loader2 className="w-4 h-4 animate-spin text-[hsl(var(--primary))]" />
                ) : (
                  <Upload className="w-4 h-4 text-[hsl(var(--primary))]" />
                )}
              </div>
            </div>
            {logoUrl && (
              <button
                onClick={() => setLogoUrl('')}
                className="text-xs text-rose-400 hover:text-rose-300 underline"
                type="button"
              >
                Clear Logo
              </button>
            )}
          </div>
        </div>

        {/* Placement Controls */}
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '16px' }}>
          <div className="form-group flex flex-col gap-1.5">
            <label className="form-label" style={{ fontSize: '0.75rem', marginBottom: 0 }}>Logo Position</label>
            <select
              value={position}
              onChange={(e) => handlePositionChange(e.target.value)}
              className="form-control"
              style={{ padding: '8px 12px', fontSize: '0.8rem' }}
            >
              <option value="top-left">Top-Left</option>
              <option value="top-right">Top-Right</option>
              <option value="center-top">Center-Top</option>
            </select>
          </div>

          <div className="form-group flex flex-col gap-1.5">
            <label className="form-label" style={{ fontSize: '0.75rem', marginBottom: 0 }}>Logo Width (Scale)</label>
            <div className="flex items-center gap-3" style={{ height: '38px' }}>
              <input
                type="range"
                min={12}
                max={48}
                step={4}
                value={scaleNum}
                onChange={(e) => setScaleNum(parseInt(e.target.value, 10))}
                className="w-full accent-[hsl(var(--primary))]"
              />
              <span className="text-xs font-mono w-10 shrink-0 text-[hsl(var(--text-secondary))]">
                w-{scaleNum}
              </span>
            </div>
          </div>
        </div>

        {/* Save Configuration */}
        <button
          onClick={handleSave}
          disabled={saving || uploading}
          className="btn btn-primary w-full flex items-center justify-center gap-2 mt-2"
          style={{ padding: '10px 16px', fontSize: '0.85rem' }}
        >
          {saving ? (
            <>
              <Loader2 className="w-4 h-4 animate-spin" />
              <span>Saving configurations...</span>
            </>
          ) : (
            <>
              <Save className="w-4 h-4" />
              <span>Save Global Brand Config</span>
            </>
          )}
        </button>
      </div>
    );
  }

  // Render Full Admin Page Component (Fallback/Original)
  return (
    <div className="glass-panel animate-fade-in-up" style={{ padding: '36px', borderTop: '2.5px solid hsl(var(--primary))' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '24px', flexWrap: 'wrap', gap: '16px' }}>
        <div>
          <h2 className="title-gradient" style={{ fontSize: '1.8rem', fontWeight: 800, margin: 0 }}>
            Brand Asset Manager
          </h2>
          <p style={{ fontSize: '0.8rem', color: 'hsl(var(--text-secondary))', marginTop: '4px' }}>
            Configure global brand logos, placement orientations, and preview parameters.
          </p>
        </div>
        <button
          onClick={fetchBrands}
          disabled={loading}
          className="btn btn-secondary flex items-center gap-2"
          style={{ padding: '8px 16px', fontSize: '0.85rem' }}
        >
          {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Settings className="w-4 h-4" />}
          Refresh List
        </button>
      </div>

      {error && (
        <div className="alert-banner alert-banner-error mb-6 flex items-center gap-2">
          <AlertTriangle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {successMsg && (
        <div className="alert-banner alert-banner-success mb-6 flex items-center gap-2 bg-emerald-500/10 border border-emerald-500/20 text-emerald-400 p-3 rounded-lg">
          <CheckCircle className="w-4 h-4 shrink-0" />
          <span>{successMsg}</span>
        </div>
      )}

      <div style={{ display: 'grid', gridTemplateColumns: '1fr', gap: '32px' }} className="lg:grid-cols-2">
        {/* Left Side: Controls Form */}
        <div className="flex flex-col gap-6">
          {/* Brand Selector */}
          <div className="form-group flex flex-col gap-2">
            <label className="form-label">Select Brand to Configure</label>
            <select
              value={selectedBrandId}
              onChange={(e) => setSelectedBrandId(e.target.value)}
              className="form-control"
              style={{ padding: '12px' }}
            >
              {brands.map(b => (
                <option key={b.id} value={b.id}>
                  {b.name} ({b.code_prefix})
                </option>
              ))}
            </select>
          </div>

          {selectedBrand && (
            <>
              {/* Logo File Uploader */}
              <div className="form-group flex flex-col gap-2">
                <label className="form-label">Transparent Brand Logo (.PNG)</label>
                <div className="flex items-center gap-4">
                  <div className="relative flex-grow">
                    <input
                      type="file"
                      accept=".png,.jpg,.jpeg"
                      onChange={handleLogoUpload}
                      disabled={uploading}
                      className="absolute inset-0 w-full h-full opacity-0 cursor-pointer z-10"
                    />
                    <div className="form-control flex items-center justify-between p-3 bg-white/5 border border-white/10 rounded-lg cursor-pointer hover:bg-white/10 transition-colors">
                      <span className="text-sm text-[hsl(var(--text-secondary))] overflow-hidden text-ellipsis whitespace-nowrap max-w-[200px]">
                        {logoUrl ? logoUrl.split('/').pop() : 'Choose logo file...'}
                      </span>
                      {uploading ? (
                        <Loader2 className="w-4 h-4 animate-spin text-[hsl(var(--primary))]" />
                      ) : (
                        <Upload className="w-4 h-4 text-[hsl(var(--primary))]" />
                      )}
                    </div>
                  </div>
                  {logoUrl && (
                    <button
                      onClick={() => setLogoUrl('')}
                      className="text-xs text-rose-400 hover:text-rose-300 underline"
                      type="button"
                    >
                      Clear Logo
                    </button>
                  )}
                </div>
              </div>

              {/* Placement Controls */}
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '20px' }}>
                <div className="form-group flex flex-col gap-2">
                  <label className="form-label">Logo Position</label>
                  <select
                    value={position}
                    onChange={(e) => handlePositionChange(e.target.value)}
                    className="form-control"
                    style={{ padding: '10px' }}
                  >
                    <option value="top-left">Top-Left</option>
                    <option value="top-right">Top-Right</option>
                    <option value="center-top">Center-Top</option>
                  </select>
                </div>

                <div className="form-group flex flex-col gap-2">
                  <label className="form-label">Logo Width (Scale: w-{scaleNum})</label>
                  <div className="flex items-center gap-3">
                    <input
                      type="range"
                      min={12}
                      max={48}
                      step={4}
                      value={scaleNum}
                      onChange={(e) => setScaleNum(parseInt(e.target.value, 10))}
                      className="w-full accent-[hsl(var(--primary))]"
                    />
                    <span className="text-xs font-mono w-10 shrink-0 text-[hsl(var(--text-secondary))]">
                      w-{scaleNum}
                    </span>
                  </div>
                </div>
              </div>

              {/* Save Configuration */}
              <button
                onClick={handleSave}
                disabled={saving || uploading}
                className="btn btn-primary w-full flex items-center justify-center gap-2 mt-4"
                style={{ padding: '14px 20px', fontSize: '1rem' }}
              >
                {saving ? (
                  <>
                    <Loader2 className="w-4.5 h-4.5 animate-spin" />
                    <span>Saving configurations...</span>
                  </>
                ) : (
                  <>
                    <Save className="w-4.5 h-4.5" />
                    <span>Save Global Brand Config</span>
                  </>
                )}
              </button>
            </>
          )}
        </div>

        {/* Right Side: Live Mini-Preview */}
        <div className="flex flex-col items-center justify-center gap-4">
          <span className="text-xs font-bold text-[hsl(var(--text-secondary))] uppercase tracking-wider">
            Live Mini-Preview (1:1 Aspect Ratio)
          </span>
          <div
            style={{
              position: 'relative',
              width: '100%',
              maxWidth: '350px',
              aspectRatio: '1/1',
              borderRadius: 'var(--radius-lg)',
              overflow: 'hidden',
              backgroundColor: '#0a0d16',
              boxShadow: 'var(--shadow-lg)',
              border: '1.5px solid hsl(var(--border-color))'
            }}
          >
            {/* Background car placeholder */}
            <img
              src="https://images.unsplash.com/photo-1533473359331-0135ef1b58bf?q=80&w=1024"
              alt="Car Preview Backdrop"
              className="w-full h-full object-cover opacity-60"
            />

            {/* Simulated Dealership Footer overlay (Layer 2) */}
            <div
              className="absolute bottom-0 w-full bg-black/60 backdrop-blur-md border-t border-white/5 py-3 px-4 flex items-center justify-between text-[10px] text-white/80 font-mono"
              style={{ zIndex: 5 }}
            >
              <span>{selectedBrand ? selectedBrand.name : 'Brand'} Showroom</span>
              <span>Premium Sales & Service</span>
            </div>

            {/* Brand Logo Overlay (Layer 3) */}
            {logoUrl ? (
              <img
                src={logoUrl.startsWith('http') ? logoUrl : `${API_BASE_URL}${logoUrl}`}
                alt="Logo Placement Preview"
                className={getPreviewClasses()}
                style={{ zIndex: 10 }}
                onError={(e) => {
                  e.target.style.display = 'none';
                  e.target.nextSibling.style.display = 'flex';
                }}
              />
            ) : null}
            
            {/* Fallback initials if no logo exists */}
            <div
              className={`absolute top-4 ${position === 'top-left' ? 'left-4' : (position === 'top-right' ? 'right-4' : 'left-1/2 -translate-x-1/2')} bg-[hsl(var(--primary))] text-white font-extrabold text-[10px] rounded-lg tracking-wider items-center justify-center uppercase`}
              style={{
                display: !logoUrl ? 'flex' : 'none',
                width: scaleNum * 1.5,
                height: 32,
                zIndex: 10
              }}
            >
              {selectedBrand ? selectedBrand.name.substring(0, 3) : 'BRND'}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
