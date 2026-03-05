import { useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  CircularProgress,
  Divider,
  Grid,
  LinearProgress,
  Stack,
  TextField,
  ToggleButton,
  ToggleButtonGroup,
  Typography,
} from "@mui/material";
import AirlineSeatReclineNormalIcon from "@mui/icons-material/AirlineSeatReclineNormal";
import LockClockIcon from "@mui/icons-material/LockClock";
import PageLayout from "../components/PageLayout";
import { createBooking, createPaymentSession, lockSeat } from "../services/api";
import type { RouteSearchResult } from "../types";

const DEMO_SEATS = Array.from({ length: 20 }, (_, i) => String(i + 1).padStart(2, "0"));

export default function BookingPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const { route, passengerId } = (location.state ?? {}) as {
    route: RouteSearchResult;
    passengerId: string;
  };

  const [selectedSeat, setSelectedSeat] = useState<string | null>(null);
  const [step, setStep] = useState<"select" | "locking" | "redirecting">("select");
  const [error, setError] = useState<string | null>(null);

  if (!route) {
    navigate("/");
    return null;
  }

  async function handleProceed() {
    if (!selectedSeat) return;
    setError(null);
    setStep("locking");

    try {
      // Phase 0: Create draft booking
      const booking = await createBooking(passengerId, route.schedule_id, selectedSeat);

      // Phase 1: Lock the seat (10-minute TTL)
      await lockSeat(booking.id);

      // Phase 2: Create Stripe checkout session
      setStep("redirecting");
      const checkoutUrl = await createPaymentSession(booking.id);

      // Navigate to Stripe hosted page
      window.location.href = checkoutUrl;
    } catch (err: unknown) {
      setStep("select");
      const msg = err instanceof Error ? err.message : "Something went wrong. Please try again.";
      setError(msg);
    }
  }

  const taxRate = 0.05;
  const basePrice = parseFloat(route.base_price);
  const tax = (basePrice * taxRate).toFixed(2);
  const total = (basePrice + parseFloat(tax)).toFixed(2);

  return (
    <PageLayout>
      {step !== "select" && (
        <LinearProgress sx={{ position: "fixed", top: 0, left: 0, right: 0, zIndex: 9999 }} />
      )}

      <Typography variant="h4" fontWeight={700} gutterBottom>
        Select Your Seat
      </Typography>
      <Typography color="text.secondary" mb={4}>
        {route.origin} → {route.destination} &nbsp;·&nbsp; {route.departure_at}
      </Typography>

      <Grid container spacing={3}>
        {/* Seat selector */}
        <Grid item xs={12} md={8}>
          <Card>
            <CardContent sx={{ p: 3 }}>
              <Stack direction="row" alignItems="center" spacing={1} mb={3}>
                <AirlineSeatReclineNormalIcon color="primary" />
                <Typography variant="h6" fontWeight={600}>
                  Choose a Seat
                </Typography>
                <Typography variant="body2" color="text.secondary" ml="auto">
                  {route.available_seats} of {route.total_seats} available
                </Typography>
              </Stack>

              <Box
                sx={{
                  bgcolor: "#f1f5f9",
                  borderRadius: 2,
                  p: 1.5,
                  mb: 2,
                  textAlign: "center",
                }}
              >
                <Typography variant="caption" color="text.secondary" fontWeight={600}>
                  DRIVER &nbsp; 🚌 &nbsp; FRONT
                </Typography>
              </Box>

              <ToggleButtonGroup
                value={selectedSeat}
                exclusive
                onChange={(_, val) => val && setSelectedSeat(val)}
                sx={{
                  display: "grid",
                  gridTemplateColumns: "repeat(5, 1fr)",
                  gap: 1,
                  "& .MuiToggleButton-root": {
                    border: "1px solid",
                    borderColor: "divider",
                    borderRadius: "8px !important",
                    py: 1.5,
                    fontWeight: 600,
                    "&.Mui-selected": {
                      bgcolor: "primary.main",
                      color: "white",
                      borderColor: "primary.main",
                      "&:hover": { bgcolor: "primary.dark" },
                    },
                  },
                }}
              >
                {DEMO_SEATS.map((seat) => (
                  <ToggleButton key={seat} value={seat}>
                    {seat}
                  </ToggleButton>
                ))}
              </ToggleButtonGroup>

              <Stack direction="row" spacing={2} mt={2}>
                <Box sx={{ display: "flex", alignItems: "center", gap: 0.5 }}>
                  <Box sx={{ width: 16, height: 16, bgcolor: "primary.main", borderRadius: 0.5 }} />
                  <Typography variant="caption">Selected</Typography>
                </Box>
                <Box sx={{ display: "flex", alignItems: "center", gap: 0.5 }}>
                  <Box sx={{ width: 16, height: 16, bgcolor: "grey.200", border: "1px solid", borderColor: "divider", borderRadius: 0.5 }} />
                  <Typography variant="caption">Available</Typography>
                </Box>
              </Stack>
            </CardContent>
          </Card>
        </Grid>

        {/* Fare summary */}
        <Grid item xs={12} md={4}>
          <Card sx={{ position: "sticky", top: 24 }}>
            <CardContent sx={{ p: 3 }}>
              <Typography variant="h6" fontWeight={700} mb={2}>
                Fare Summary
              </Typography>
              <Stack spacing={1.5}>
                <Stack direction="row" justifyContent="space-between">
                  <Typography color="text.secondary">Base fare</Typography>
                  <Typography fontWeight={600}>{route.currency} {route.base_price}</Typography>
                </Stack>
                <Stack direction="row" justifyContent="space-between">
                  <Typography color="text.secondary">Tax (5%)</Typography>
                  <Typography fontWeight={600}>{route.currency} {tax}</Typography>
                </Stack>
                <Divider />
                <Stack direction="row" justifyContent="space-between">
                  <Typography fontWeight={700}>Total</Typography>
                  <Typography fontWeight={700} color="primary" variant="h6">
                    {route.currency} {total}
                  </Typography>
                </Stack>
              </Stack>

              {selectedSeat && (
                <Box
                  sx={{
                    mt: 2,
                    p: 1.5,
                    bgcolor: "primary.50",
                    borderRadius: 2,
                    border: "1px solid",
                    borderColor: "primary.200",
                  }}
                >
                  <Typography variant="body2" fontWeight={600} color="primary">
                    Seat {selectedSeat} selected
                  </Typography>
                </Box>
              )}

              {error && (
                <Alert severity="error" sx={{ mt: 2 }}>
                  {error}
                </Alert>
              )}

              <Button
                variant="contained"
                fullWidth
                size="large"
                sx={{ mt: 3 }}
                disabled={!selectedSeat || step !== "select"}
                onClick={handleProceed}
                startIcon={
                  step !== "select" ? (
                    <CircularProgress size={18} color="inherit" />
                  ) : (
                    <LockClockIcon />
                  )
                }
              >
                {step === "locking"
                  ? "Locking seat..."
                  : step === "redirecting"
                  ? "Redirecting to payment..."
                  : "Lock Seat & Pay"}
              </Button>

              <Typography variant="caption" color="text.secondary" display="block" textAlign="center" mt={1.5}>
                Seat held for 10 minutes while you complete payment
              </Typography>
            </CardContent>
          </Card>
        </Grid>
      </Grid>
    </PageLayout>
  );
}
