/**
 * SiKesik — Main JavaScript
 * Drag & drop, file preview, loading indicator, chart initialization
 */

document.addEventListener('DOMContentLoaded', function () {

    // ============================================================
    // Drag & Drop Upload
    // ============================================================
    const dropZone = document.getElementById('drop-zone');
    const fileInput = document.getElementById('file-input');
    const dropZoneContent = document.getElementById('drop-zone-content');
    const dropZonePreview = document.getElementById('drop-zone-preview');
    const previewImage = document.getElementById('preview-image');
    const previewFilename = document.getElementById('preview-filename');
    const previewSize = document.getElementById('preview-size');
    const previewRemove = document.getElementById('preview-remove');
    const btnClassify = document.getElementById('btn-classify');
    const classifyForm = document.getElementById('classify-form');

    if (dropZone && fileInput) {
        // Drag events
        ['dragenter', 'dragover'].forEach(event => {
            dropZone.addEventListener(event, (e) => {
                e.preventDefault();
                e.stopPropagation();
                dropZone.classList.add('drag-over');
            });
        });

        ['dragleave', 'drop'].forEach(event => {
            dropZone.addEventListener(event, (e) => {
                e.preventDefault();
                e.stopPropagation();
                dropZone.classList.remove('drag-over');
            });
        });

        // Drop handler
        dropZone.addEventListener('drop', (e) => {
            const files = e.dataTransfer.files;
            if (files.length > 0) {
                fileInput.files = files;
                handleFileSelect(files[0]);
            }
        });

        // File input change handler
        fileInput.addEventListener('change', (e) => {
            if (e.target.files.length > 0) {
                handleFileSelect(e.target.files[0]);
            }
        });

        // Remove preview
        if (previewRemove) {
            previewRemove.addEventListener('click', (e) => {
                e.preventDefault();
                e.stopPropagation();
                resetUpload();
            });
        }
    }

    function handleFileSelect(file) {
        // Validate file type
        const validTypes = ['image/jpeg', 'image/jpg', 'image/png'];
        if (!validTypes.includes(file.type)) {
            showAlert('Format file tidak didukung. Gunakan JPG atau PNG.', 'error');
            resetUpload();
            return;
        }

        // Validate file size (10MB)
        const maxSize = 10 * 1024 * 1024;
        if (file.size > maxSize) {
            showAlert('Ukuran file melebihi 10 MB.', 'error');
            resetUpload();
            return;
        }

        // Show preview
        const reader = new FileReader();
        reader.onload = (e) => {
            if (previewImage) previewImage.src = e.target.result;
            if (previewFilename) previewFilename.textContent = file.name;
            if (previewSize) previewSize.textContent = formatFileSize(file.size);

            if (dropZoneContent) dropZoneContent.classList.add('d-none');
            if (dropZonePreview) dropZonePreview.classList.remove('d-none');
            if (btnClassify) btnClassify.disabled = false;
        };
        reader.readAsDataURL(file);
    }

    function resetUpload() {
        if (fileInput) fileInput.value = '';
        if (previewImage) previewImage.src = '';
        if (dropZoneContent) dropZoneContent.classList.remove('d-none');
        if (dropZonePreview) dropZonePreview.classList.add('d-none');
        if (btnClassify) btnClassify.disabled = true;
    }

    function formatFileSize(bytes) {
        if (bytes >= 1048576) return (bytes / 1048576).toFixed(1) + ' MB';
        if (bytes >= 1024) return (bytes / 1024).toFixed(1) + ' KB';
        return bytes + ' bytes';
    }

    // ============================================================
    // Form Submit — Loading Indicator
    // ============================================================
    if (classifyForm) {
        classifyForm.addEventListener('submit', function () {
            const btnText = document.querySelector('.btn-classify-text');
            const btnLoading = document.querySelector('.btn-classify-loading');

            if (btnText) btnText.classList.add('d-none');
            if (btnLoading) btnLoading.classList.remove('d-none');
            if (btnClassify) btnClassify.disabled = true;

            // Show loading overlay
            showLoadingOverlay();
        });
    }

    function showLoadingOverlay() {
        // Create overlay if not exists
        let overlay = document.querySelector('.loading-overlay');
        if (!overlay) {
            overlay = document.createElement('div');
            overlay.className = 'loading-overlay';
            overlay.innerHTML = `
                <div class="loading-content">
                    <div class="loading-spinner"></div>
                    <div class="loading-text">Menganalisis Foto Ikan...</div>
                    <div class="loading-subtext">MobileNetV3 & ResNet50 sedang memproses</div>
                </div>
            `;
            document.body.appendChild(overlay);
        }

        // Activate with slight delay for animation
        requestAnimationFrame(() => {
            overlay.classList.add('active');
        });
    }

    // ============================================================
    // Alert Helper
    // ============================================================
    function showAlert(message, type) {
        const container = document.querySelector('.container');
        if (!container) return;

        const alertDiv = document.createElement('div');
        alertDiv.className = `alert alert-${type === 'error' ? 'danger' : type} alert-dismissible fade show sikesik-alert mt-3`;
        alertDiv.innerHTML = `
            <i class="bi bi-exclamation-triangle-fill me-2"></i>
            ${message}
            <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
        `;

        const main = document.querySelector('main');
        if (main) {
            main.insertBefore(alertDiv, main.firstChild);
        }

        // Auto-dismiss after 5 seconds
        setTimeout(() => {
            alertDiv.classList.remove('show');
            setTimeout(() => alertDiv.remove(), 300);
        }, 5000);
    }

    // ============================================================
    // Auto-dismiss Bootstrap Alerts
    // ============================================================
    const alerts = document.querySelectorAll('.sikesik-alert');
    alerts.forEach(alert => {
        setTimeout(() => {
            alert.classList.remove('show');
            setTimeout(() => alert.remove(), 300);
        }, 6000);
    });

    // ============================================================
    // Smooth Scroll for Navbar
    // ============================================================
    const navbar = document.getElementById('main-navbar');
    if (navbar) {
        window.addEventListener('scroll', () => {
            if (window.scrollY > 50) {
                navbar.style.boxShadow = '0 4px 30px rgba(10, 61, 98, 0.4)';
            } else {
                navbar.style.boxShadow = '0 4px 20px rgba(10, 61, 98, 0.3)';
            }
        });
    }

    // ============================================================
    // Animate elements on scroll (intersection observer)
    // ============================================================
    const observerOptions = {
        threshold: 0.1,
        rootMargin: '0px 0px -50px 0px'
    };

    const observer = new IntersectionObserver((entries) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                entry.target.style.opacity = '1';
                entry.target.style.transform = 'translateY(0)';
                observer.unobserve(entry.target);
            }
        });
    }, observerOptions);

    // Observe cards
    document.querySelectorAll('.class-card, .step-card, .stat-card, .about-card').forEach(card => {
        card.style.opacity = '0';
        card.style.transform = 'translateY(20px)';
        card.style.transition = 'opacity 0.6s ease, transform 0.6s ease';
        observer.observe(card);
    });

});
