import React, { useState, useEffect } from 'react';
import { Download, Copy, Check, Eye, EyeOff, Image as ImageIcon, Loader2, AlertCircle } from 'lucide-react';

export default function ImageCard({ 
  index, 
  image, 
  prompt, 
  subject, 
  variation, 
  status, 
  error, 
  provider,
  initialDealershipText = 'Authorized Dealership',
  initialAddressText = 'Premium Sales & Service',
  initialContactText = '',
  templateImageUrl = null,
  templateUrlLight = null,
  templateUrlDark = null,
  layoutMetadata = null,
  safeZoneBbox = null,
  dealershipCode = '',
  selectedOverlayId = '',
  aspectRatio = null,
  brand = null,
  footerUrl = null,
  onPreview = null
}) {
  const [copied, setCopied] = useState(false);
  const [showPrompt, setShowPrompt] = useState(!image && status !== 'loading');
  const [merging, setMerging] = useState(false);
  const [resolvedTemplateUrl, setResolvedTemplateUrl] = useState(templateImageUrl);

  const containerPaddingTop = aspectRatio === '16:9' ? '56.25%' : (aspectRatio === '4:5' ? '125%' : '100%');
  const tplWidth = aspectRatio === '16:9' ? 1920 : 1080;
  const tplHeight = aspectRatio === '4:5' ? 1350 : 1080;

  useEffect(() => {
    // 1. If we don't have variants or image, default to the main templateImageUrl prop
    if (!image || !templateUrlLight || !templateUrlDark) {
      setResolvedTemplateUrl(templateImageUrl);
      return;
    }

    // 2. We have image and light/dark variant paths.
    // If the image is a relative path, prepend host
    const absoluteImageUrl = image.startsWith('http') ? image : `http://localhost:8000${image}`;

    // Helper functions for region calculation and brightness logic
    const parsePct = (val) => {
      if (!val) return 0;
      try {
        return typeof val === 'string' ? parseInt(val.replace('%', ''), 10) : parseInt(val, 10);
      } catch (e) {
        return 0;
      }
    };

    const getLogoRegionBox = (imgW, imgH, metadata) => {
      if (!metadata) {
        return { x: 0, y: 0, width: imgW, height: Math.floor(imgH * 0.25) };
      }
      
      const topPct = parsePct(metadata.negative_space_top);
      const botPct = parsePct(metadata.negative_space_bottom);
      const leftPct = parsePct(metadata.negative_space_left);
      const rightPct = parsePct(metadata.negative_space_right);

      const maxSide = Math.max(topPct, botPct, leftPct, rightPct);

      if (maxSide === 0) {
        return { x: 0, y: 0, width: imgW, height: Math.floor(imgH * 0.25) };
      }

      if (maxSide === topPct) {
        return { x: 0, y: 0, width: imgW, height: Math.floor(imgH * (topPct / 100)) };
      } else if (maxSide === botPct) {
        const h = Math.floor(imgH * (botPct / 100));
        return { x: 0, y: imgH - h, width: imgW, height: h };
      } else if (maxSide === leftPct) {
        return { x: 0, y: 0, width: Math.floor(imgW * (leftPct / 100)), height: imgH };
      } else {
        const w = Math.floor(imgW * (rightPct / 100));
        return { x: imgW - w, y: 0, width: w, height: imgH };
      }
    };

    // Calculate brightness of target region in browser
    const img = new Image();
    img.crossOrigin = "anonymous";
    img.onload = () => {
      try {
        const canvas = document.createElement('canvas');
        const ctx = canvas.getContext('2d');
        if (!ctx) {
          setResolvedTemplateUrl(templateUrlDark || templateUrlLight || templateImageUrl);
          return;
        }

        const imgW = img.naturalWidth || img.width;
        const imgH = img.naturalHeight || img.height;
        const box = getLogoRegionBox(imgW, imgH, layoutMetadata);

        // Ensure positive dimensions
        const boxW = Math.max(1, box.width);
        const boxH = Math.max(1, box.height);

        canvas.width = boxW;
        canvas.height = boxH;

        ctx.drawImage(img, box.x, box.y, boxW, boxH, 0, 0, boxW, boxH);

        const imgData = ctx.getImageData(0, 0, boxW, boxH);
        const data = imgData.data;
        let totalLuma = 0;
        let count = 0;

        for (let i = 0; i < data.length; i += 4) {
          const r = data[i];
          const g = data[i + 1];
          const b = data[i + 2];
          // Luma = 0.299*R + 0.587*G + 0.114*B
          const luma = 0.299 * r + 0.587 * g + 0.114 * b;
          totalLuma += luma;
          count++;
        }

        const avgBrightness = count > 0 ? totalLuma / count : 128;

        // If background is dark (brightness < 130), choose light template. Otherwise, dark.
        if (avgBrightness < 130) {
          setResolvedTemplateUrl(templateUrlLight || templateUrlDark || templateImageUrl);
        } else {
          setResolvedTemplateUrl(templateUrlDark || templateUrlLight || templateImageUrl);
        }
      } catch (e) {
        console.error("Error running canvas image analysis:", e);
        setResolvedTemplateUrl(templateUrlDark || templateUrlLight || templateImageUrl);
      }
    };
    img.onerror = () => {
      console.warn("Failed to load image for canvas analysis, using default template.");
      setResolvedTemplateUrl(templateUrlDark || templateUrlLight || templateImageUrl);
    };
    img.src = absoluteImageUrl;

  }, [image, templateImageUrl, templateUrlLight, templateUrlDark, layoutMetadata, index]);

  const handleCopy = async (e) => {
    if (e) e.stopPropagation();
    try {
      await navigator.clipboard.writeText(prompt);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch (err) {
      console.error('Failed to copy text: ', err);
    }
  };

  const handleDownload = (e) => {
    if (e) e.stopPropagation();
    if (!image) return;
    const targetImage = selectedOverlayId ? image.replace('/final/', '/') : image;
    const link = document.createElement('a');
    link.href = targetImage;
    // Format download name using subject and variation
    const cleanSubject = (subject || 'image').toLowerCase().replace(/\s+/g, '_');
    const cleanVariation = (variation || 'variation').toLowerCase().replace(/\s+/g, '_');
    link.download = selectedOverlayId ? `${cleanSubject}_${cleanVariation}.jpg` : `branded_${cleanSubject}_${cleanVariation}.jpg`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  };

  // Predefined gradients for loading / placeholder cards
  const placeholderGradients = [
    'linear-gradient(135deg, #4f46e5 0%, #06b6d4 100%)',
    'linear-gradient(135deg, #a855f7 0%, #ec4899 100%)',
    'linear-gradient(135deg, #f97316 0%, #eab308 100%)',
    'linear-gradient(135deg, #10b981 0%, #06b6d4 100%)',
    'linear-gradient(135deg, #ec4899 0%, #f43f5e 100%)'
  ];
  
  const currentGradient = placeholderGradients[index % placeholderGradients.length];

  // 1. Loading Variation Card State
  if (status === 'loading') {
    return (
      <div className="glass-card flex flex-col h-full animate-fade-in-up" style={{ animationDelay: `${index * 80}ms` }}>
        <div style={{ position: 'relative', width: '100%', paddingTop: containerPaddingTop, overflow: 'hidden', background: '#0a0d16' }}>
          <div style={{
            position: 'absolute',
            top: 0,
            left: 0,
            width: '100%',
            height: '100%',
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            justifyContent: 'center',
            color: 'hsl(var(--text-secondary))',
            padding: '24px',
            textAlign: 'center'
          }}>
            <Loader2 className="w-10 h-10 mb-3 text-[hsl(var(--secondary))] animate-spin" />
            <h4 style={{ fontFamily: 'var(--font-title)', fontWeight: 700, fontSize: '1.1rem', color: '#fff' }}>
              {variation}
            </h4>
            <span style={{ fontSize: '0.75rem', color: 'hsl(var(--text-muted))', marginTop: '6px' }}>
              Setting up layout & lighting...
            </span>
          </div>
        </div>
        <div style={{ padding: '16px', display: 'flex', flexDirection: 'column', flexGrow: 1, gap: '12px' }}>
          <span style={{ fontSize: '0.8rem', color: 'hsl(var(--text-muted))', fontFamily: 'monospace' }}>
            Processing photoshoot variation concurrently...
          </span>
        </div>
      </div>
    );
  }

  // 2. Failed Variation Card State
  if (status === 'failed') {
    return (
      <div className="glass-card flex flex-col h-full animate-fade-in-up" style={{ animationDelay: `${index * 80}ms` }}>
        <div style={{ position: 'relative', width: '100%', paddingTop: containerPaddingTop, overflow: 'hidden', background: '#1a0d12' }}>
          <div style={{
            position: 'absolute',
            top: 0,
            left: 0,
            width: '100%',
            height: '100%',
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            justifyContent: 'center',
            color: 'hsl(var(--error))',
            padding: '20px',
            textAlign: 'center'
          }}>
            <AlertCircle className="w-10 h-10 mb-2" />
            <h4 style={{ fontFamily: 'var(--font-title)', fontWeight: 700, fontSize: '1.05rem', color: '#fff' }}>
              {variation} Failed
            </h4>
            <p style={{ fontSize: '0.7rem', opacity: 0.8, marginTop: '4px', wordBreak: 'break-word', display: '-webkit-box', WebkitLineClamp: 3, WebkitBoxOrient: 'vertical', overflow: 'hidden' }}>
              {error || 'Request Timeout'}
            </p>
          </div>
        </div>
        
        <div style={{ padding: '16px', display: 'flex', flexDirection: 'column', flexGrow: 1, gap: '10px' }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
            <span style={{ fontFamily: 'var(--font-title)', fontWeight: 700, fontSize: '0.8rem', color: '#fff' }}>
              Copy Prompt Variation
            </span>
            <button onClick={handleCopy} className="btn-icon" title="Copy prompt text" style={{ padding: '4px', color: copied ? '#10b981' : undefined }}>
              {copied ? <Check className="w-3 h-3" /> : <Copy className="w-3 h-3" />}
            </button>
          </div>
          <div style={{
            fontSize: '0.75rem',
            lineHeight: '1.35',
            color: 'hsl(var(--text-secondary))',
            background: 'rgba(0,0,0,0.25)',
            padding: '10px',
            borderRadius: '6px',
            border: '1px solid rgba(255,255,255,0.03)',
            maxHeight: '70px',
            overflowY: 'auto',
            fontFamily: 'monospace'
          }}>
            {prompt}
          </div>
        </div>
      </div>
    );
  }



  const handleDownloadBranded = async (e) => {
    if (e) e.stopPropagation();
    if (!image) return;
    setMerging(true);
    try {
      const absoluteImageUrl = image.startsWith('http') ? image : `http://localhost:8000${image}`;
      
      let response;
      if (selectedOverlayId) {
        // Direct merge on-demand API call
        const payload = {
          base_image_url: absoluteImageUrl,
          dealership_id: selectedOverlayId.toString()
        };
        response = await fetch(`http://localhost:8000/api/images/merge-on-demand`, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json'
          },
          body: JSON.stringify(payload)
        });
      } else {
        // Fallback original query-string GET API call
        if (!dealershipCode) return;
        const queryUrl = encodeURIComponent(absoluteImageUrl);
        const queryCode = encodeURIComponent(dealershipCode);
        const downloadUrl = `http://localhost:8000/api/images/download-branded?generated_image_url=${queryUrl}&dealership_code=${queryCode}`;
        response = await fetch(downloadUrl);
      }

      if (!response.ok) {
        throw new Error(`Server returned ${response.status}`);
      }
      const blob = await response.blob();
      const blobUrl = window.URL.createObjectURL(blob);
      
      const link = document.createElement('a');
      link.href = blobUrl;
      const cleanSubject = (subject || 'image').toLowerCase().replace(/\s+/g, '_');
      const cleanVariation = (variation || 'variation').toLowerCase().replace(/\s+/g, '_');
      link.download = `branded_${cleanSubject}_${cleanVariation}.jpg`;
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      window.URL.revokeObjectURL(blobUrl);
    } catch (err) {
      console.error("Error downloading branded banner:", err);
      alert("Failed to download branded banner. Falling back to local default overlay download.");
      handleDownload();
    } finally {
      setMerging(false);
    }
  };

  // 3. Success / Completed Card State
  // Parse safeZoneBbox JSON if it's a string
  let parsedSafeZoneBbox = safeZoneBbox;
  if (parsedSafeZoneBbox && typeof parsedSafeZoneBbox === 'string') {
    try {
      parsedSafeZoneBbox = JSON.parse(parsedSafeZoneBbox);
    } catch (e) {
      console.error("Failed to parse safeZoneBbox:", e);
      parsedSafeZoneBbox = null;
    }
  }

  // Calculate percentages based on template dimensions (1080x1080)
  const safeStyles = parsedSafeZoneBbox && resolvedTemplateUrl ? {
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

  return (
    <>
      <div className="glass-card flex flex-col h-full animate-fade-in-up" style={{ animationDelay: `${index * 80}ms` }}>
        {/* Image Panel */}
        <div 
          onClick={(e) => {
            if (onPreview) {
              onPreview(resolvedTemplateUrl);
            }
          }}
          style={{
            position: 'relative',
            width: '100%',
            paddingTop: containerPaddingTop,
            overflow: 'hidden',
            borderRadius: '8px',
            backgroundColor: '#060913',
            cursor: onPreview ? 'pointer' : 'default'
          }}
        >
          {image ? (
            <div style={{ position: 'absolute', top: 0, left: 0, width: '100%', height: '100%' }}>
              {!selectedOverlayId ? (
                /* Pre-composed final image directly from backend */
                <img
                  src={image}
                  alt={variation}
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
                  {/* Layer 0 (Full Background AI Image to prevent black voids in alignment/aspect gaps) */}
                  <img
                    src={image.replace('/final/', '/')}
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
                    src={image.replace('/final/', '/')}
                    alt={variation}
                    style={safeStyles}
                  />
                  
                  {/* Layer 2: Modular Overlay / Legacy Overlay Fallback */}
                  {brand && footerUrl ? (
                    <>
                      {/* Layer 2a (The Footer): local dealership address bar */}
                      {footerUrl && (
                        <img
                          src={footerUrl.startsWith('http') ? footerUrl : `http://localhost:8000${footerUrl}`}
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
                          src={brand.masterLogoUrl.startsWith('http') ? brand.masterLogoUrl : `http://localhost:8000${brand.masterLogoUrl}`}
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
                      {resolvedTemplateUrl && (
                        <img
                          src={resolvedTemplateUrl.startsWith('http') ? resolvedTemplateUrl : `http://localhost:8000${resolvedTemplateUrl}`}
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
                          src={resolvedTemplateUrl.startsWith('http') ? resolvedTemplateUrl : `http://localhost:8000${resolvedTemplateUrl}`}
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
              


              {/* Layer 3 (Hover Action Overlay) */}
              {selectedOverlayId ? (
                <div 
                  className="hover-action-overlay"
                  style={{
                    position: 'absolute',
                    top: 0,
                    left: 0,
                    width: '100%',
                    height: '100%',
                    background: 'rgba(10, 15, 30, 0.75)',
                    opacity: 0,
                    display: 'flex',
                    flexDirection: 'column',
                    alignItems: 'center',
                    justifyContent: 'center',
                    gap: '12px',
                    padding: '16px',
                    transition: 'opacity 0.25s ease',
                    zIndex: 20
                  }}
                >
                  <span style={{
                    color: 'white',
                    fontSize: '0.75rem',
                    fontWeight: 700,
                    letterSpacing: '0.05em',
                    textTransform: 'uppercase',
                    background: 'rgba(0, 0, 0, 0.4)',
                    padding: '4px 10px',
                    borderRadius: '4px'
                  }}>
                    {variation}
                  </span>
                  {onPreview && (
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        if (onPreview) {
                          onPreview(resolvedTemplateUrl);
                        }
                      }}
                      className="btn"
                      style={{
                        padding: '8px 16px',
                        background: 'rgba(255, 255, 255, 0.1)',
                        border: '1px solid rgba(255, 255, 255, 0.2)',
                        color: 'white',
                        fontWeight: '800',
                        fontSize: '0.8rem',
                        borderRadius: '6px',
                        cursor: 'pointer',
                        display: 'flex',
                        alignItems: 'center',
                        gap: '6px',
                        width: 'auto',
                        justifyContent: 'center',
                        marginTop: '4px'
                      }}
                    >
                      <Eye className="w-4 h-4" />
                      <span>Preview Branded</span>
                    </button>
                  )}
                  {dealershipCode && (
                    <button
                      onClick={handleDownloadBranded}
                      disabled={merging}
                      className="btn"
                      style={{
                        padding: '10px 18px',
                        background: 'linear-gradient(to right, #10b981, #059669)',
                        color: 'white',
                        fontWeight: '800',
                        fontSize: '0.85rem',
                        border: 'none',
                        borderRadius: '6px',
                        cursor: 'pointer',
                        display: 'flex',
                        alignItems: 'center',
                        gap: '8px',
                        boxShadow: '0 4px 12px rgba(16, 185, 129, 0.2)'
                      }}
                    >
                      {merging ? (
                        <>
                          <Loader2 className="w-4 h-4 animate-spin" />
                          <span>Merging...</span>
                        </>
                      ) : (
                        <>
                          <Download className="w-4 h-4" />
                          <span>Download Merged</span>
                        </>
                      )}
                    </button>
                  )}
                </div>
              ) : (
                /* Fallback Original Hover Menu */
                <div style={{
                  position: 'absolute',
                  top: 0,
                  left: 0,
                  width: '100%',
                  height: '100%',
                  background: 'linear-gradient(to top, rgba(10, 15, 30, 0.95) 0%, rgba(10, 15, 30, 0.3) 60%, transparent 100%)',
                  opacity: 0,
                  display: 'flex',
                  alignItems: 'flex-end',
                  justifyContent: 'space-between',
                  padding: '16px',
                  transition: 'opacity 0.25s ease',
                  zIndex: 20
                }}
                className="hover-overlay"
                >
                  <span style={{ fontSize: '0.8rem', fontWeight: 600, color: 'rgba(255,255,255,0.7)' }}>
                    {variation}
                  </span>
                  <div style={{ display: 'flex', gap: '8px' }}>
                    {onPreview && (
                      <button onClick={(e) => {
                        e.stopPropagation();
                        if (onPreview) {
                          onPreview(resolvedTemplateUrl);
                        }
                      }} className="btn-icon" title="Preview Image">
                        <Eye className="w-4 h-4" />
                      </button>
                    )}
                    <button onClick={handleDownload} className="btn-icon" title="Download Image">
                      <Download className="w-4 h-4" />
                    </button>
                    <button onClick={handleCopy} className="btn-icon" title="Copy Prompt">
                      {copied ? <Check className="w-4 h-4 text-green-400" /> : <Copy className="w-4 h-4" />}
                    </button>
                  </div>
                </div>
              )}
            </div>
          ) : (
            <div style={{
              position: 'absolute',
              top: 0,
              left: 0,
              width: '100%',
              height: '100%',
              background: currentGradient,
              display: 'flex',
              flexDirection: 'column',
              alignItems: 'center',
              justifyContent: 'center',
              color: '#fff',
              padding: '24px',
              textAlign: 'center'
            }}>
              <ImageIcon className="w-12 h-12 mb-3 opacity-80" style={{ transform: 'scale(1.1)', filter: 'drop-shadow(0 4px 6px rgba(0,0,0,0.2))' }} />
              <h4 style={{ fontFamily: 'var(--font-title)', fontWeight: 700, fontSize: '1.1rem', textShadow: '0 2px 4px rgba(0,0,0,0.3)' }}>
                {variation} Placeholder
              </h4>
              <span style={{ fontSize: '0.75rem', opacity: 0.8, marginTop: '4px', textShadow: '0 1px 2px rgba(0,0,0,0.3)' }}>
                Ready for generation
              </span>
            </div>
          )}
        </div>

        {/* Content description box */}
        <div style={{ padding: '16px', display: 'flex', flexDirection: 'column', flexGrow: 1, gap: '12px' }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '8px' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
              <span style={{ fontFamily: 'var(--font-title)', fontWeight: 800, fontSize: '0.9rem', color: 'hsl(var(--secondary))', letterSpacing: '0.03em' }}>
                {(variation || '').toUpperCase()}
              </span>
              {provider && (
                <span style={{
                  fontSize: '0.62rem',
                  fontWeight: 800,
                  background: provider === 'openai' ? 'rgba(16, 185, 129, 0.12)' : 'rgba(6, 182, 212, 0.12)',
                  color: provider === 'openai' ? '#10b981' : '#06b6d4',
                  border: provider === 'openai' ? '1px solid rgba(16, 185, 129, 0.25)' : '1px solid rgba(6, 182, 212, 0.25)',
                  padding: '1px 5px',
                  borderRadius: '4px',
                  textTransform: 'uppercase',
                  letterSpacing: '0.03em'
                }}>
                  {provider === 'openai' ? 'DALL-E 3' : 'Pollinations'}
                </span>
              )}
            </div>
            <div style={{ display: 'flex', gap: '6px' }}>
              {image && (
                <button
                  onClick={(e) => { e.stopPropagation(); setShowPrompt(!showPrompt); }}
                  className="btn-icon"
                  title={showPrompt ? "Hide Prompt" : "Show Prompt"}
                  style={{ padding: '6px' }}
                >
                  {showPrompt ? <EyeOff className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
                </button>
              )}
              <button
                onClick={handleCopy}
                className="btn-icon"
                title="Copy prompt text"
                style={{ padding: '6px', color: copied ? '#10b981' : undefined }}
              >
                {copied ? <Check className="w-3.5 h-3.5" /> : <Copy className="w-3.5 h-3.5" />}
              </button>
            </div>
          </div>

          {showPrompt && (
            <div style={{
              fontSize: '0.75rem',
              lineHeight: '1.4',
              color: 'hsl(var(--text-secondary))',
              background: 'rgba(0,0,0,0.2)',
              padding: '12px',
              borderRadius: '6px',
              border: '1px solid rgba(255,255,255,0.03)',
              whiteSpace: 'pre-line',
              maxHeight: '100px',
              overflowY: 'auto',
              fontFamily: 'monospace'
            }}
            className="animate-fade-in-up"
            >
              {prompt}
            </div>
          )}

          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', marginTop: 'auto', width: '100%' }}>
            {image ? (
              <>
                <button onClick={handleDownload} className="btn btn-secondary" style={{ width: '100%', fontSize: '0.8rem', padding: '8px' }}>
                  <Download className="w-3.5 h-3.5" /> Download Raw Image
                </button>
                {dealershipCode && (
                  <button
                    onClick={handleDownloadBranded}
                    disabled={merging}
                    className="btn btn-primary w-full"
                    style={{
                      fontSize: '0.8rem',
                      padding: '8px',
                      background: 'linear-gradient(to right, #10b981, #059669)',
                      border: 'none',
                      color: 'white',
                      fontWeight: 'bold',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      gap: '6px'
                    }}
                  >
                    {merging ? (
                      <>
                        <Loader2 className="w-3.5 h-3.5 animate-spin" />
                        <span>Merging...</span>
                      </>
                    ) : (
                      <>
                        <Download className="w-3.5 h-3.5" />
                        <span>Download Branded Banner ⬇️</span>
                      </>
                    )}
                  </button>
                )}
              </>
            ) : (
              <button onClick={handleCopy} className="btn btn-primary w-full" style={{ fontSize: '0.8rem', padding: '8px' }}>
                {copied ? (
                  <span style={{ display: 'inline-flex', alignItems: 'center', gap: '4px' }}>
                    <Check className="w-3.5 h-3.5" /> Copied!
                  </span>
                ) : (
                  <span style={{ display: 'inline-flex', alignItems: 'center', gap: '4px' }}>
                    <Copy className="w-3.5 h-3.5" /> Copy Prompt
                  </span>
                )}
              </button>
            )}
          </div>
        </div>
      </div>


      
      <style>{`
        .glass-card:hover .hover-overlay,
        .glass-card:hover .hover-action-overlay {
          opacity: 1 !important;
        }
      `}</style>
    </>
  );
}
