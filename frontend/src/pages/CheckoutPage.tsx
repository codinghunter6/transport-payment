import { useEffect } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { Box, CircularProgress, Typography } from "@mui/material";
import PageLayout from "../components/PageLayout";

/**
 * Intermediate page shown briefly while Stripe redirects back.
 * In most flows, Stripe redirects directly to /booking/confirmation?session_id=...
 * This page handles the case where the user lands here mid-redirect.
 */
export default function CheckoutPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const sessionId = searchParams.get("session_id");

  useEffect(() => {
    if (sessionId) {
      navigate(`/booking/confirmation?session_id=${sessionId}`, { replace: true });
    } else {
      navigate("/", { replace: true });
    }
  }, [sessionId, navigate]);

  return (
    <PageLayout>
      <Box display="flex" flexDirection="column" alignItems="center" justifyContent="center" minHeight="40vh">
        <CircularProgress size={48} />
        <Typography mt={3} color="text.secondary">
          Processing your payment...
        </Typography>
      </Box>
    </PageLayout>
  );
}
