import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  CircularProgress,
  Divider,
  Stack,
  Typography,
} from "@mui/material";
import CheckCircleOutlineIcon from "@mui/icons-material/CheckCircleOutline";
import DirectionsBusIcon from "@mui/icons-material/DirectionsBus";
import EventSeatIcon from "@mui/icons-material/EventSeat";
import ScheduleIcon from "@mui/icons-material/Schedule";
import PageLayout from "../components/PageLayout";
import { getBooking } from "../services/api";
import type { Booking } from "../types";

export default function ConfirmationPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const bookingId = searchParams.get("booking_id");
  const [booking, setBooking] = useState<Booking | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!bookingId) {
      navigate("/");
      return;
    }
    getBooking(bookingId)
      .then(setBooking)
      .catch(() => setError("Could not load your booking details."))
      .finally(() => setLoading(false));
  }, [bookingId, navigate]);

  if (loading) {
    return (
      <PageLayout>
        <Box display="flex" justifyContent="center" alignItems="center" minHeight="40vh">
          <CircularProgress />
        </Box>
      </PageLayout>
    );
  }

  if (error || !booking) {
    return (
      <PageLayout>
        <Alert severity="error">{error ?? "Booking not found."}</Alert>
        <Button sx={{ mt: 2 }} onClick={() => navigate("/")}>Back to Search</Button>
      </PageLayout>
    );
  }

  const [origin, destination] = (booking.route_description ?? " → ").split(" → ");

  return (
    <PageLayout maxWidth="sm">
      <Box textAlign="center" mb={4}>
        <CheckCircleOutlineIcon sx={{ fontSize: 72, color: "success.main", mb: 1 }} />
        <Typography variant="h4" fontWeight={700}>
          Booking Confirmed!
        </Typography>
        <Typography color="text.secondary" mt={1}>
          Your seat is reserved. Check your email for the full confirmation.
        </Typography>
      </Box>

      <Card>
        <CardContent sx={{ p: 3 }}>
          <Typography variant="overline" color="text.secondary" fontWeight={600}>
            Booking Reference
          </Typography>
          <Typography variant="h5" fontWeight={700} mb={3}>
            #{booking.id.slice(0, 8).toUpperCase()}
          </Typography>

          <Stack spacing={2}>
            <Stack direction="row" spacing={1.5} alignItems="center">
              <DirectionsBusIcon color="primary" />
              <Box>
                <Typography variant="caption" color="text.secondary">Route</Typography>
                <Typography fontWeight={600}>{origin} → {destination}</Typography>
              </Box>
            </Stack>

            <Stack direction="row" spacing={1.5} alignItems="center">
              <EventSeatIcon color="primary" />
              <Box>
                <Typography variant="caption" color="text.secondary">Seat Number</Typography>
                <Typography fontWeight={600}>{booking.seat_number}</Typography>
              </Box>
            </Stack>

            <Stack direction="row" spacing={1.5} alignItems="center">
              <ScheduleIcon color="primary" />
              <Box>
                <Typography variant="caption" color="text.secondary">Status</Typography>
                <Typography fontWeight={600} color="success.main">{booking.status}</Typography>
              </Box>
            </Stack>
          </Stack>

          <Divider sx={{ my: 2.5 }} />

          <Stack spacing={1}>
            <Stack direction="row" justifyContent="space-between">
              <Typography color="text.secondary" variant="body2">Fare</Typography>
              <Typography variant="body2">{booking.currency} {booking.total_amount}</Typography>
            </Stack>
            <Stack direction="row" justifyContent="space-between">
              <Typography color="text.secondary" variant="body2">Tax</Typography>
              <Typography variant="body2">{booking.currency} {booking.tax_amount}</Typography>
            </Stack>
            <Divider />
            <Stack direction="row" justifyContent="space-between">
              <Typography fontWeight={700}>Total Paid</Typography>
              <Typography fontWeight={700} color="primary">
                {booking.currency} {booking.total_amount}
              </Typography>
            </Stack>
          </Stack>
        </CardContent>
      </Card>

      <Stack direction="row" spacing={2} mt={3} justifyContent="center">
        <Button variant="outlined" onClick={() => navigate("/")}>
          Book Another Trip
        </Button>
      </Stack>
    </PageLayout>
  );
}
